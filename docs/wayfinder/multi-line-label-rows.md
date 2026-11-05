# `ij.gui.MultiLineLabel`: four labels, and ij1 lays out none of them either

[#507](https://github.com/aseeber/PyFiji/issues/507). No Fiji was launched, no lock was
taken, nothing was built, and the only thing in `build/` that was read is the unpacked ij1
source. [`mechanism-reach.tsv`](mechanism-reach.tsv) was re-derived.

The ticket asked about **five** `GenericDialog` widgets and the fifteen labels they gate.
The answer is that the five are not one kind of thing, and the line between them is not the
widget — it is **where the port raises**. Four of the five refuse inside the `add*` call and
so refuse on every arm. One refuses in `layout`, which
[#167](https://github.com/aseeber/PyFiji/issues/167) moved it to on purpose, and
`GenericDialog.showDialog` under macro options returns **above** `layout`. So that one gated
four labels and, on the arm all four committed cells were taken on, gated none of them.

That is [#502](https://github.com/aseeber/PyFiji/issues/502)'s finding one mechanism over,
and this time the entry had written down its own refutation and the refutation had been read
as colour for four tickets.

---

## 0. The ruling, in one paragraph

`GenericDialog.showDialog()` under macro options is `dispose(); return;`
(`GenericDialog.java:1509-1512`). `src/pyfiji/ij1/generic_dialog.py`'s `show_dialog` is that
arm transcribed, and its `layout` — where #167 put the multi-line label's refusal, *"refused
where the height is wanted"* — is below the return. `tools/command_effects.js:2334` drives
every row through `IJ.run(label, options)`, so no cell in
[`command-effects.tsv`](command-effects.tsv) was taken on a path that calls `pack()`.
`report_mechanism_queue`'s published meaning is the test, in its own words: *one label here
is one label that runs the day that mechanism lands*. For all four, that number was zero.

`ij.gui.MultiLineLabel` is therefore retired from `command_survey.MECHANISM_NAMES` — the
**second** name retired for naming nothing rather than for being paid, after
`GridBagLayout's column-growth pass` five tickets earlier. Both were refusals raised in
`generic_dialog.layout`. Eleven labels across the two tickets were queued behind a layout
their cells never asked for.

---

## 1. What was measured, and how

#502's method exactly. Each label was registered to its real command (`executer.register`
with the class and the `arg` column of its own effect row), an ADR 0014 specimen was staged
with `command_survey.precondition`, the thread was named `Run$_…` and given
`macro.set_options("path=<tmp>/o.tif", thread)` — `command_effects.js:517`'s own string —
and `executer.run(label)` was called. `IJ.logs` and `macro.aborted()` were read afterwards,
because a `NotTranscribed` swallowed into the log is how a row can look like it ran.

| label | where its macro arm stops | verdict |
|---|---|---|
| `Compiler...` | nowhere — runs whole and writes `.javac.target=8` | **runs** |
| `AVI...` | `avi_reader._refuse`, nine statements lower | `AVI_Reader's RIFF demuxer` |
| `Save` | nothing of the dialog is reached: `FileSaver.java:53` is `if (!IJ.isMacro())` | `IJ.saveAs` |
| `Save XY Coordinates...` | nowhere — runs whole and writes a file that is not Fiji's | `ResultsTable.saveAs` |

One runs, three re-file, the entry retires. Each of the three stops somewhere different,
which is why one name became three and the vocabulary grew while the queue fell.

---

## 2. `Compiler...`, and the clause that had been sitting in its own refusal

`ij1/compiler.py`'s sentence for this row said, in the string the queue reads:

> *…`ij1/generic_dialog.py` has named it since #167 and refuses in layout rather than in
> add_message — **which is why the macro arm this row's measured cell was taken on runs the
> whole dialog and writes .javac.target**…*

A refusal sentence that records that the measured arm runs past the thing it names is not a
refusal with a caveat on it. Under the queue's own definition it is the entry's refutation,
written inside the entry. `tests/test_compiler_rows.py` had been driving
`Compiler().run("options")` directly and asserting the preference the reference recorded
since #356 — the evidence was complete and in the same file as the filing.

What kept the two apart was [#324](https://github.com/aseeber/PyFiji/issues/324)'s rule,
quoted in this module's docstring: *"a row whose only interactive path raises is not a row
that runs."* #502 overturned it, on this class's own neighbour. `FFT Options...` — the row
#324's sentence was written for — ran out of that overturning one ticket earlier, so the rule
and its first customer were retired together and this row was left behind by five tickets.

The row now goes through `executer.run` on the harness's own door and its cell,
`command-effects.tsv:130`, is `prefs=(+.javac.target=8)` on both specimens. The file half —
96 keys becoming 97 — stays ADR 0011's refusal. `cs.observable` cannot grade the cell at all:
`prefs` is not one of the 29 keys `snapshot` answers, so the value is read back out of the
preference and matched against the committed string.

**A click still cannot draw this dialog** and nothing about that changed. The multi-line
label is still unbuilt, the growth pass behind it still wants 262 px where the `Target:` pair
gives 101, and both measurements are still asserted. They are a click's shortfall now,
recorded in prose and counted by `silent_arms.ROW_EXPOSURE`, rather than a mechanism the
queue is ranking.

---

## 3. `AVI...`, where the registry and the code had been disagreeing all along

`ij1/avi_reader.py` holds **two** sentences for one method and has since #500:
`NOT_TRANSCRIBED_SENTENCE` for the click, which stops at `:529`'s two-line `addMessage`, and
`DEMUXER_SENTENCE` for the macro arm, which reaches `run:307`. `MENU_GAPS` carried the first
and `_refuse()` raises the second. **Driving the row raises the demuxer sentence**; the queue
has been reporting the other one.

The second sentence's own comment says why it exists:

> *…because it is the answer to **what does paying `ij.gui.MultiLineLabel` buy this row**,
> which is a question the queue's largest-first ordering invites and cannot answer.*

The answer is *nothing*, and #502's rule reads that question in the opposite direction: a
mechanism that buys a label nothing is not that label's mechanism. So the sentence written to
record what the queue could not see is the evidence that the queue was looking at the wrong
arm.

`AVI_Reader's RIFF demuxer` is therefore declared again. #500 wrote it into
`MECHANISM_NAMES` and `mechanism_reach.SITES`, drove the row, saw the click stop above it,
and took it out inside the same ticket — the only entry either table has ever had removed and
restored. The site comes back unchanged, `("ij.plugin.AVI_Reader", "openAndReadHeader")`,
which is the useful part: the **graph** reading was right both times and what was wrong was
never in that file.

This row is also where `docs/wayfinder/import-rows.md`'s *no new vocabulary* claim finally
fails, and `tests/test_import_rows.py` records the failure rather than dropping the
assertion. The claim held for two tickets on a filing that was wrong.

> **The row runs as of [#637](https://github.com/aseeber/PyFiji/issues/637)**, which built
> the demuxer against a reference of its own making and retired
> `AVI_Reader's RIFF demuxer` from `MECHANISM_NAMES` and `mechanism_reach.SITES` for the
> second and last time. Both sentences above are still in `ij1/avi_reader.py` and
> **neither is live**: `MENU_GAPS` is empty, so the module keeps two records of what it
> used to refuse and `command_survey.mechanism_named` answers `None` for both.
> `tests/test_import_rows.py` asserts that in one place, because a struck sentence that
> reworded into a declared name would file a row that does not exist.
>
> The section above stands as #507's reading and all of it held. What it could not say —
> and what no re-reading of it could have said — is that the **committed cell** for this
> row never enters the demuxer at all: `command-effects.tsv:58` is `openAndReadHeader:633`
> throwing on a path that is not there, three statements in.
> `docs/wayfinder/avi-reader-rows.md` is where that is worked out.

---

## 4. `Save`, where the cell and the refusal were in one file disagreeing

`FileSaver.save` (`FileSaver.java:42-69`) puts its overwrite prompt behind `:53`'s
`if (!IJ.isMacro())`. `IJ.isMacro()` is `macroRunning || Interpreter.getInstance()!=null`
(`IJ.java:440-442`), and `macroRunning` is the bracket `IJ.run` sets around itself
(`:324-327`) — the door `command_effects.js` drove every row through. **The prompt is not on
the measured arm.** Both committed specimens are stacks (`64x64x17`, `96x64x16`), so `:64`'s
`getStackSize()>1` is true on both and the arm is `:63`'s `IJ.saveAs(imp, "tif", path)`.

`tests/test_commands.py` was already asserting this, on both specimens, in the test directly
above the refusal check:

> *"a save that opened a dialog or made a window would have moved more than the files on disk
> and the changes flag"*

— and the cell's 6 ms and 14 ms say the same thing a second way. The cell was right and the
sentence beside it named a widget the cell proves was never shown.

`IJ.saveAs` is declared as the mechanism and named for the method rather than the class, for
`GenericDialog.addSlider`'s reason. What makes it a mechanism rather than one missing
statement is its shape: `IJ.java:2078-2150` is sixteen arms on a lowercased format string,
three of which return into an encoder and thirteen of which rewrite the argument into a *menu
label* and re-enter the command table through `run(imp, format, "save="+path)`. The arm this
row takes is the first, into `IJ.saveAsTiff` (`:2155-2171`) — whose body is already here,
`save_as_tiff_stack` at `file_saver.py:224` and `update_image_plus` at `:934`, which is where
the cell's `img.chg=1>0` comes from. Transcribing that one arm would be naming a dispatcher
after a single outcome, which `ij.io.ImageWriter` already cost this vocabulary once.

---

## 5. `Save XY Coordinates...`, the one that runs and should not

Both committed specimens carry `roi=32,32,16,16`, so `XYCoordinates.java:28-31` sends both
down `saveSelectionCoordinates` — the door with the cell. Driven, it **runs to the end**: no
refusal, nothing logged, no abort. The full-image door is the one that meets the multi-line
label, and no measured arm takes it.

The file it writes is not Fiji's:

| | PyFiji | `command-effects.tsv:366` |
|---|---|---|
| specimen a | 2,811 bytes | `o.tif:2800:44123408` |
| specimen b | 3,339 bytes | `o.tif:3328:0f014fd6` |

Eleven bytes on each, which is exactly the heading line `X\tY\tValue\r\n`. **Both sides write
that line**: `ResultsTable.saveAs:1378` guards it with the field `saveColumnHeaders`, whose
initialiser is `!Prefs.dontSaveHeaders` (`:70`), and `Prefs.java:578`'s loader for
`dontSaveHeaders` is **commented out** — so it is `!false` on every install, whatever
`IJ_Prefs.txt` holds. Removing the heading line makes the lengths agree to the byte on both
specimens and the CRC32s still differ (`170a9e8a` against `44123408`, `704d60ca` against
`0f014fd6`), so the residue is eleven characters inside the 256 rows, over value columns three
and five digits wide.

The coordinates are not in doubt. `cs.observable(["img.px"])` on the staged specimen
reproduces Fiji's own `d3ad2131` and `95e1f19c` — the before-values the cells themselves
carry — so the pixels, the selection and its bounds all agree and what disagrees is the
rendering.

**Nothing in this tree compares these bytes.** `xy-coordinates-reference.tsv` grades 260 cells
of both writers and not one byte of the file, which is why the four figures are in the refusal
sentence itself and `tests/test_xy_coordinates.py` drives the row to hold them. A `--compare`
over the written bytes is what would settle the remaining eleven characters, and no instrument
here does that for any row.

The row keeps a refusal rather than being released, for ADR 0018 §2's reason and #502's own
argument at `Roi Defaults...`: until now the `MENU_GAPS` entry was the only thing standing
between a click-with-a-selection and a wrong file on disk, because #482 deleted this module's
`_refuse` and nothing replaced it. *A row that under-performs silently is worse than one that
refuses*, and this one was under-performing silently behind an entry filed for an unrelated
reason.

---

## 6. The other eleven labels, and why they are a different kind of thing

The same drive, over the four widgets whose refusal is raised inside the `add*` call. Those
raises fire on every arm, so unlike the entry above these rows really are stopped where their
sentences say — **with three exceptions, and the exceptions are not about the widgets at
all.**

| label | mechanism | where its macro arm stops |
|---|---|---|
| `Make Circular Selection...` | `GenericDialog.addSlider` | `generic_dialog.add_slider` |
| `Rotate... ` | `GenericDialog.addSlider` | `generic_dialog.add_slider` |
| `Translate...` | `GenericDialog.addSlider` | `generic_dialog.add_slider` |
| `Gamma...` | `GenericDialog.addSlider` | `image_math.show_dialog`'s own `_refuse`, above the dialog |
| `Remove Outliers...` | `GenericDialog.addSlider` | `rank_filters._refuse`, above the dialog |
| `Convolve...` | `GenericDialog.addTextAreas` | `generic_dialog.add_text_areas` |
| `Enlarge...` | `GenericDialog.addToSameRow` | `generic_dialog.add_to_same_row` |
| `Convert...` | `GenericDialog.addPanel` | ~~`batch_converter._refuse`~~ — **the row runs since [#561](https://github.com/aseeber/PyFiji/issues/561)** and reaches `arrange_grid`'s column-growth raise instead |
| `Set Scale...` | `GenericDialog.addPanel` | **not the widget** — see below |
| `Calibrate...` | `GenericDialog.addTextAreas` | **not the widget** — see below |
| `Properties...` | `GenericDialog.addToSameRow` | **not the widget** — see below |

Eight of the eleven reach the widget on the measured arm, three of those eight through a
`_refuse` standing above the dialog rather than at the call — #502's shape, and worth
re-reading whenever one of those three mechanisms is paid, because a refusal that stands
early cannot say what is behind it.

### The three that never reach their widget

`Set Scale...` and `Calibrate...` both stop at `PlugInFilterRunner`'s capability check with
`"<label>" requires an image of type:` and an aborted macro. The cause is in the port and not
in ij1: **both `setup` methods return `0` where ij1 returns a flag word.**

    ScaleDialog.java:21      return DOES_ALL+NO_CHANGES;          scale_dialog.py:336   return 0
    Calibrator.java:50       return DOES_ALL-DOES_RGB+NO_CHANGES; calibrator.py:264     return 0

Both Python lines carry ij1's line number as their comment, so each reads as a transcription
of the return it is not. `Properties...` stops earlier still, in
`plugin_filter_runner.py:733`, on `ImageProperties.run() got an unexpected keyword argument
'roi'` — a signature the runner cannot call.

**None of the three is observable today**, which is the point: all three classes are declared
in `MENU_GAPS` only, so nothing ever registers them and no click ever reaches the runner.
They are `silent_arms.ROW_EXPOSURE`'s subject seen from the inside — a module whose absences
are named and whose row is declined for an unrelated reason can hold a defect indefinitely.

This ticket does **not** re-file those three. A probe that registers a class the tree has
never registered is not the same measurement as a row running, and the honest reading is that
their filings are *unverified* rather than wrong: whether `addPanel` and `addTextAreas` and
`addToSameRow` are what those rows wait on cannot be answered until the three defects above
are fixed, and fixing them belongs to whoever pays those mechanisms. What is settled is that
nobody can claim the eleven were checked — three of them were not, and now the tree says so.

### All three defects are fixed as of [#525](https://github.com/aseeber/PyFiji/issues/525)

The paragraph above is the ticket that found them and this is the one that paid them. All
three of #507's readings held, and the third was the sharpest:

* `scale_dialog.py` returns `DOES_ALL + NO_CHANGES` and `calibrator.py` returns
  `DOES_ALL - DOES_RGB + NO_CHANGES`, both imported from `ij1/plugin_filter.py`.
  `tests/test_plugin_filter_flags.py` is the derivation that would have caught them: it
  parses every `setup(String, ImagePlus)` out of the pinned ij1 tree, folds the ones whose
  `return` is a constant flag word, folds the port's side in the port's own namespace, and
  compares. Ten pairs fold on both sides today and the two defects were two of them.
* `ImageProperties.run` now takes `PlugInFilterRunner`'s signature. #507 could only see that
  from a probe; #525 landed the row, so a click reaches the runner and the suite reaches the
  call.

**`addToSameRow` is also paid**, so the two rows filed against it — `Enlarge...` and
`Properties...` — both run, and the table above loses two of its eleven. The other nine
stand, and the re-reading this section asked for is now available for the one row whose
filing the defect was hiding: with its flag word right, `Set Scale...` reaches its dialog and
stops at `gd.addPanel` exactly where `batch_converter.PANEL_ABSENT` says, and `Calibrate...`
reaches `gd.addTextAreas` at `showDialog:98`. **Both filings were correct**, which is worth
recording because the honest position for one ticket was that nobody knew.

---

## 7. What the ruling cost, counted where it is counted

* **The mechanism queue** 106 → 105, by exactly the one label that runs.
* **`command_survey.MECHANISM_NAMES`** 44 → 46 — one retired, three declared. The largest
  single growth that pin has had, from a ticket that built nothing. A name that was wrong
  about four rows was hiding three real stopping points.
* **`mechanism_reach.tsv`** 44 × 6 → 46 × 6: 6 rows out, 18 in, and **all 258 survivors
  byte-identical**. Nothing about ij1 moved, so nothing about the walk could. The two new
  readings sit at opposite ends of the asset — `AVI_Reader's RIFF demuxer` at `name = 2/422`,
  the same two rows the retired entry had, and `IJ.saveAs` at `416/422`, the widest `name` in
  the table and exactly the over-report a dispatcher's site predicts.
* **`silent_arms.ROW_EXPOSURE`** 151 → 152. `Compiler...` left a gap table on a module that
  keeps a named-absence heading for `javac`, so the row joined the blind spot the day it
  started running. #502 recorded this trade at six; this is the same agreement at one, and
  that tool's ledger argues there why it is not a conservation law.
* **`port_barrier`** unmoved at 262 / 295 / 97. No refusal was added or removed — three were
  re-worded and one registration moved, which this instrument is right not to see.
* **`claim_audit`** finds nothing retired, and its triage ceiling held at 62. **It nearly did
  not, twice, and the second time was this file.** A first draft of `ij1/compiler.py`'s ledger
  ended a clause with that tool's `waits on #N` idiom immediately followed by a semicolon and
  a ticket number — the pattern allows thirty characters between the two — so a *citation* was
  counted as a deferral. It was rewritten rather than the ceiling raised, because a full stop
  is enough to tell the two apart.

  Then this section quoted the offending clause verbatim and the candidate came back, at
  `multi-line-label-rows.md` instead of at `compiler.py`. **A document explaining a
  prose-sweep false positive is inside the prose sweep.** `tools/redaction_sweep.py` spells
  its search terms in halves *"so this file is not its own first hit"* and
  `tools/claim_audit.py` writes its own idiom as `"later tick" + "et"`; the same discipline
  applies to prose about either, and nothing in the tree says so. So the clause is described
  here and not reproduced, which is the only reason this bullet can exist at all.
* **The cited-files set** in `tests/test_command_registry.py` loses `Compiler.java` and gains
  `AVI_Reader.java` and `Prefs.java`. The second arrival is the first citation in that set
  pointing at a line that **does not execute** — `Prefs.java:578` — and it earns the place,
  because without it §5's eleven bytes have two explanations instead of one.

---

## 8. What this ticket did not do

* **It built no widget.** All five are still absent and `ij1/generic_dialog.py` still names
  all five. `java.awt.Scrollbar` and `java.awt.TextArea` have no row in
  [`awt-peer-metrics.tsv`](awt-peer-metrics.tsv) and taking one is a `jjs` run this loop
  cannot make.
* **It did not re-file the three unverified rows of §6**, and said why.
* **It did not find the eleven characters.** §5 narrows them to the rendering of 256 rows
  whose coordinates are Fiji's own, and names the instrument that would close it.
* **`ij.gui.MultiLineLabel` is still worth building**, and the reading that makes it cheap is
  recorded here because this ticket is the one that looked: it is **not a native peer**.
  `MultiLineLabel extends Canvas` and computes its own `getPreferredSize` in Java —
  `max(min_width, max_width + 2*6)` by `num_lines * fm.getHeight() + 2*6`
  (`MultiLineLabel.java:79-82`, margins at `:10-11`) — so unlike every other entry in the peer
  table its size is derivable from ij1's source plus one `FontMetrics` reading. For the
  dialog's own font that reading is already committed: `awt-peer-metrics.tsv:2` gives
  `fm.getHeight() = 16` at `Dialog 12`. For a component with a font of its own it is not —
  `addMessage(text, IJ.font10, …)` is what `AVI_Reader:529` and `Compiler:275-276` pass, the
  sweep records peer `prefH` per size and `fm.getHeight()` only at 12, and one
  `(getHeight, peerHeight)` pair cannot separate `peerH = getHeight + 7` from anything else
  that passes through it. **One more `row("font", …)` per swept size in
  `tools/awt_dialog_peers.js` would settle it** — that script is in `fiji-locks`' *neither*
  bucket, so the measurement costs no lock and no launch.
