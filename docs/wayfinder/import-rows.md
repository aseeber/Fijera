# `File > Import`'s seven remaining rows, and the one file all seven were measured on

[7 unbuilt rows in File > Import, all at the invariant
tier](https://github.com/aseeber/PyFiji/issues/331). One submenu at one tier is ADR 0014's
ticket unit, and this is the **third** submenu ticket, after
[#351](https://github.com/aseeber/PyFiji/issues/351)'s `Process > Binary` and
[#321](https://github.com/aseeber/PyFiji/issues/321)'s `Plugins > Utilities`. #351's four
rows were all one class's; #321's eight were eight classes and these seven are seven, and
ADR 0014:156-159 is why the last two look like that: *at the invariant tier the class is
scattered and the submenu is the only coherent unit*.

> **Every one of the seven cells is a read of the same 224-byte TIFF, and not one of the
> seven rows imports TIFFs.** Five of them never reach their reader's work; two do, and only
> one of those two is handed a file in its own format.

| row | class | first absence | verdict | mechanism |
|---|---|---|---|---|
| `Text Image... ` | `ij.plugin.TextReader` | none | **runs** | — |
| `XY Coordinates... ` | `ij.plugin.XY_Reader` | none on the measured arm | **runs** | — |
| `Stack From List...` | `ij.plugin.ListVirtualStack` | none on the measured arm | **runs** | — |
| `Raw...` | `ij.plugin.Raw` | none ([#510](https://github.com/aseeber/PyFiji/issues/510); `FileOpener.openImage`, `ImportDialog.java:214-215` until then) | **runs** | — |
| `TIFF Virtual Stack...` | `ij.plugin.FileInfoVirtualStack` | `TiffDecoder.getTiffInfo`, `:78-82` (#510; `FileOpener.openImage`, `:115-116` until then — see §4) | refuses | `TiffDecoder.getTiffInfo` |
| `Text File... ` | `ij.plugin.TextFileReader` | `new TextWindow(...)`, `:15` | refuses | a non-image top-level window |
| `AVI...` | `ij.plugin.AVI_Reader` | `addMessage`, `:529` (a click) / `openAndReadHeader`, `:307` (a macro) | refuses | `ij.gui.MultiLineLabel` ([#500](https://github.com/aseeber/PyFiji/issues/500); `IJ.getDirectory`'s unbuilt arms until then — see §5a) |

**Seven rows, three built, four refusals, and zero new mechanism names** at #331 — and
**four built, three refusals, two names this submenu now owns alone** after
[#507](https://github.com/aseeber/PyFiji/issues/507) and
[#510](https://github.com/aseeber/PyFiji/issues/510). Read the figures off
`.venv/Scripts/python.exe tools/command_survey.py --pane mechanism`; the table above is what
each row's own module declares and `tests/test_import_rows.py` derives the tally from the
registry rather than from this file.

> **ALL SEVEN RUN. The table above is #510's snapshot and its last three `refuses` cells
> are spent**, one per landing: `Text File... ` at
> [#528](https://github.com/aseeber/PyFiji/issues/528),
> `TIFF Virtual Stack...` at [#581](https://github.com/aseeber/PyFiji/issues/581) and
> `AVI...` at [#637](https://github.com/aseeber/PyFiji/issues/637), which also retired
> `AVI_Reader's RIFF demuxer` from the mechanism vocabulary. Every section below is the
> reading its own ticket took and is left as written; what is *current* is the registry,
> and `tests/test_import_rows.py` is what asks it. One correction is repaired here rather
> than left to the reader, because it is a claim about the present in the imperative:
> §6's *"a ticket for it should commission an AVI reference"* was taken up —
> `docs/wayfinder/avi-reader-reference.tsv` is that reference, 76 rows of ij1's own
> `AVI_Reader` under `jjs`, and `docs/wayfinder/avi-reader-rows.md` is its prose.

## 1. Seven rows, seven classes, and three of the labels carry a trailing space

`IJ_Props.txt` spells `import04`, `import05` and `import12` with a space before the closing
quote — `Text Image... `, `Text File... `, `XY Coordinates... ` — and `import02`,
`import09`, `import10`, `import11` without one. The label **is** the key `executer.COMMANDS`
holds, so a module that trimmed it would register a row nothing draws and the drawn row
would go on refusing as `NotBuilt` with nothing in the tree looking wrong.
`test_the_three_labels_with_a_trailing_space_are_the_props_files_own` asks the props file
rather than the modules, for exactly that reason.

The seven classes have nothing else in common. Three of them extend `ij.VirtualStack`
(`ListVirtualStack`, `FileInfoVirtualStack`, `AVI_Reader`), two are 67 and 18 lines whole,
and one is 1,634. `Stack From List...` is also the only row of the seven whose class the
inventory could not locate in a jar (`command-inventory.tsv:86`, `jar=null`).

## 2. One specimen, seven readers, and six of the cells never reach a pixel

The effect sweep drives every row through `IJ.run(label, options)` with one fixed options
string (`tools/command_effects.js:517`):

    var OPTIONS = "path=" + W + "/o.tif";

`o.tif` is an 8×8 `ByteProcessor` at `x*8+y` written through Fiji's own `FileSaver`
(`command_effects.js:1970-1977`) — **224 bytes**, the file
[#372](https://github.com/aseeber/PyFiji/issues/372) needed for its *length* and this ticket
needs for its *bytes*. `tests/test_import_rows.py` §2 rebuilds it through PyFiji's
`FileSaver` so nothing out of `build/` is involved.

What the seven cells are, then, is one TIFF read seven ways:

| row | what the cell records | how far it got |
|---|---|---|
| `Raw...` | a 512×512 8-bit plane, `img.px=cc6a9b5d` | the whole read |
| `TIFF Virtual Stack...` | an 8×8 8-bit plane, `img.px=39a3c4c7` | the whole read |
| `Text Image... ` | `Text Reader: Line 2 is not the same length as the first line.` | `countLines`' guard |
| `XY Coordinates... ` | the same string, byte for byte | the same guard |
| `Stack From List...` | `The first file on the list does not exist:` + 158 bytes of header | the `exists` test |
| `Text File... ` | a window called `o.tif` | the constructor |
| `AVI...` | `An error occurred reading the AVI file.` + two JVM stack frames | `RandomAccessFile`'s open |

Only `TIFF Virtual Stack...` was handed a file in the format its row imports.
`Raw...` reads the header bytes as pixels — 262,144 of them out of 224, the rest of the
plane being the zero fill `ImageReader` leaves — and the other five are a TIFF being read as
a text image, a text file, a list of file names and an AVI.

**Read what an invariant cell covers before quoting it as a whole bar.**
`docs/wayfinder/macro-fork.tsv` marks six of these seven *one arm of two*: the reference
answered every dialog through the macro door, so every checkbox read `false` rather than its
shipped default. `Stack From List...` is marked **refused** outright, on its
`Use Virtual Stack` box; `XY Coordinates... ` is the one row of the seven with **no fork
site** at all, because it opens no dialog and reads no checkbox of its own.

## 3. Two rows, one guard, and one recorded string

`command-effects.tsv:51` and `:59` are byte-identical on both specimens, and the string in
both is `Text Reader: …` — not `XY Reader`. `XY_Reader.run:17-20` is

    TextReader tr = new TextReader();
    ImageProcessor ip = tr.open();
    if (ip==null) return;

so the dialog, the read and the `IJ.error` are all `TextReader`'s, and this row's own three
messages are all past that return. One string grades four cells across two classes, and the
second class contributes nothing to it —
`tests/test_gel_analyzer.py::test_this_is_the_one_built_row_whose_cell_the_instrument_cannot_check_at_all`
records that as the seventh reason to read its `blind` list rather than its total.

What the guard is: `countLines` (`TextReader.java:99-136`) walks the file with a
`java.io.StreamTokenizer` under six syntax calls, and throws when a line's word count
differs from the previous line's. Two details of it are worth the transcription on their own
and neither is visible from the message:

* **`width` is the first non-empty line's word count and is never revised** (`:118-119`), so
  the message's *"the first line"* is literal while its line *number* is where the walk
  stopped. A 4, 4, 3 file says `Line 3` and `width` is still 4.
* **an empty line is not a line** (`:116-117`), and **the last line counts only if it is as
  wide as the first** (`:134-135`) — so a file whose final row is short loses it in silence
  rather than raising.

`read` (`:138-166`) is a second tokenizer over the same text with the same table and
**`eolIsSignificant` not set**, so the words stream in row-major order with nothing marking
a row. The two passes agree only through `width`.

`XY_Reader`'s own arithmetic (`:27-43`) is transcribed — the integer test is a truncation and
not a round, the perimeter sum omits the closing segment, and the POLYGON/FREEROI choice
divides by the *point* count rather than the segment count — and the two arms past it refuse
by name: `IJ.showMessage` for a plane that is not two columns, and `PolygonRoi`'s constructor
for the selection itself (`PolygonRoi.java:570-578` derives the box from the vertices and
rewrites them relative to it; `:588-591` deletes the selection instead of setting it when
the shape is degenerate).

## 4. `ij.io.FileOpener` twice, and the dialog in front of it is not the gap

> **PAID BY [#510](https://github.com/aseeber/PyFiji/issues/510), AND THE TWO ROWS WENT TWO
> WAYS.** `ij1/file_opener.py` and `ij1/image_reader.py` are the class and the reader under
> it, `ij1/import_dialog.py` is the form in front, and `Raw...` **runs** — reproducing
> `img.px=cc6a9b5d` from this side, which is the assertion this section's last paragraph said
> would be the cheapest grader available. `File ▸ Revert` ran with it, by an arm none of the
> text below predicted: `revertToSaved:343-344` sends anything whose path does not end
> `.raw` to `IJ.openImage`, so a TIFF reverts through `ij.io.Opener` and
> `ImagePlus.setImage` and reads no pixel through `ImageReader` at all.
>
> **`TIFF Virtual Stack...` re-filed instead of running**, onto the call one *above* the
> class that was built. The paragraph below beginning *"`TIFF Virtual Stack...` stops one
> class earlier than the one it names"* has been true since #331 and is now the row's
> declared mechanism as well: `TiffDecoder.getTiffInfo`. What follows it is kept as written,
> because the ruling it argues — that naming the decoder is not reopening ADR 0012 — is the
> ruling #510 acted on, with one correction stated at the end of this section.

Two rows stop at the same class, by different routes:

    Raw.run:19-20            ->  ImportDialog.openImage  ->  FileOpener.openImage  :214-215
    FileInfoVirtualStack.run ->  init, then open          ->  FileOpener.openImage  :115-116

`ij1/opener.py` is `ij.io.Opener` **plus the header half of `FileOpener`** — `setCalibration`
and `decodeDescriptionString`, which ADR 0012's seam kept — and the half that turns a
`FileInfo` into pixels through `ij.io.ImageReader` is not here. `File ▸ Revert` has named
that class since [#305](https://github.com/aseeber/PyFiji/issues/305)
(`commands.NOT_TRANSCRIBED['revert']`) and had it to itself; it now has three rows.

**Neither row is stopped by its dialog, and that is measured rather than assumed.** Every
widget `ImportDialog.showDialog` builds (`ImportDialog.java:73-113`) exists in
`ij1/generic_dialog.py` — `add_choice`, five `add_numeric_field`s, four `add_checkbox`es and
`add_help` — and every field it fills is a field of `ij1/file_info.FileInfo`, transcribed at
both ends by [#89](https://github.com/aseeber/PyFiji/issues/89). The form and the object are
here; only the reader under them is missing. `Raw...`'s recorded 512×512 8-bit plane is three
dialog *defaults* (`ImportDialog.java:31-36`) and not a property of the file, which is what
`tests/test_import_rows.py` §6 asserts against the cell.

**`TIFF Virtual Stack...` stops one class earlier than the one it names, and the reason is a
ruling.** `init` reaches `new TiffDecoder(dir, name).getTiffInfo()` (`:76-80`) before `open`
reaches `FileOpener`, and ADR 0012 named `TiffDecoder`'s 881 lines of IFD walking as the half
deliberately **not** reproduced, because tifffile does it. So a mechanism called
`ij.io.TiffDecoder` would declare a debt this project ruled it does not owe: what that row
needs there is the same seam applied a second time — a `FileInfo[]` built off
`opener.TiffHeader` — and what it needs *after* it is a class nobody has. The refusal is
placed at `:76` and names what is forty lines below it, and the module docstring is where
that split is stated rather than in the sentence, because
`test_the_patterns_are_disjoint_over_every_live_refusal` allows a refusal exactly one
mechanism name.

**The virtual stack is not the gap either.** ADR 0007's `image_plus.FilePlanes` exists —
paths, a shape, a dtype and a reader — and `FileInfoVirtualStack.java:120`'s
`new ImagePlus(fi.fileName, this)` is what it is for. `folder_opener.run` says the same about
its own `Use virtual stack` arm: the seam is here and nothing routes to it yet.
`list_virtual_stack.run` is the third refusal to name it and the first that is not behind a
checkbox — `folder_opener`'s two are, and this one is on the row's own path.

> **The one correction #510 makes to the two paragraphs above**, and it is to the sentence
> *"a mechanism called `ij.io.TiffDecoder` would declare a debt this project ruled it does
> not owe"*. That reads the ruling one notch too wide. ADR 0012 gave away the **IFD walk**,
> and `opener.read_header` is that half, built and measured; what `getTiffInfo` owes on top
> of it is the `FileInfo[]` the same paragraph asks for two sentences later — one `FileInfo`
> per IFD, carrying the offset, the type and the geometry `ij.io.FileOpener` reads. Naming
> the *method* for that array is not naming the 881 lines, and `file_info.py:290-294`'s three
> deliberately absent decoder fields are the same ruling written from the other end. So the
> row's mechanism is `TiffDecoder.getTiffInfo`, and `ij.VirtualStack` — which the paragraph
> above is about — is the **second** absence behind it rather than the first.

> **[#581](https://github.com/aseeber/PyFiji/issues/581) paid both and the row runs**, so
> what is left of the three paragraphs above is one reading worth keeping and one correction.
>
> The correction is to *"ADR 0007's `image_plus.FilePlanes` exists … and
> `new ImagePlus(fi.fileName, this)` is what it is for"*. It is not: `FilePlanes` is keyed on
> **one path per plane**, and a multi-IFD TIFF is one path at many offsets. The stack half is
> a new `PlaneSource` — `ij1/virtual_stack.py`, which *is* `ij.VirtualStack` — and the
> sentence above had read a seam's existence as a seam's fit. `tools/command_survey.py`
> caught that in prose at #539 and nothing graded it for four tickets.
>
> The reading is #556's price and it held. Forty statements for the decoder transport, and
> *"this one would free no row"* — true, measured in advance, and the reason this ticket paid
> both halves in one commit instead of landing the cheap one and moving a refusal forty lines
> down. A queue entry that names the nearer of two absences is a queue entry that
> under-reports its own cost, which is now written into
> `tests/test_command_registry.py`'s ledger as the sixth way a mechanism name can mislead.

## 5. 1,634 lines, and the first absence is one line inside a default argument

`AVI_Reader` is the largest class this ticket touched and none of it is what stops the row.
`run` (`:299-305`) assigns `path = arg` — `""` from every menu row — and calls `showDialog`,
whose second statement is

    if (path==null || path.length()==0)                                     :512
        path = Prefs.get(PATH_KEY, IJ.getDir("downloads")+"movie.avi");      :513

**Java evaluates that second argument before it calls `Prefs.get`**, so `IJ.getDir` runs on
every invocation whether the `avi.reader.path` preference exists or not. `IJ.getDir` is an
alias that forwards (`IJ.java:1927-1930`) to `IJ.getDirectory` (`:1865-1913`), of whose
fourteen arms `ij1/ij.py` builds four and names ten, and `downloads` is one of the ten —
[#158](https://github.com/aseeber/PyFiji/issues/158)'s door, with four rows already waiting
behind it. So the row costs no new name and the class it is filed under is not its own.

**The cheap gap in front is what keeps this refusal honest, and that is worth saying out
loud.** The `downloads` arm is one `System.getProperty("user.home")` read. `ij1/ij.py`'s
standing rule is that *an arm taken for free is how a scope grows a rung nobody measured*,
and the four arms it does build each arrived with a ticket that owned them — but the
consequence here is sharper than usual: build it, and the next absence is the demuxer. A RIFF
chunk walk, `BITMAPINFOHEADER`, the AVI-2 `indx`/`ix00` indices, eight uncompressed pixel
layouts, four YUV subsamplings, and MJPG with Huffman tables synthesised (`:1488-1560`) —
against **no AVI file anywhere in this repository's evidence**. No `command-effects.tsv` cell
reads one and no `File ▸ Open Samples` row is one. ADR 0012's rule is that a transcription
with no specimen is a guess wearing a citation, so that work needs a purpose-built reference
before it needs a transcriber.

**And this row's recorded cell has no faithful form even on the arm it did reach.**
`exceptionMessage` (`:1479-1486`) builds the message as

    e + "\n" + e.getStackTrace()[0] + "\n" + e.getStackTrace()[1]

and the two frames the reference recorded are `java.io.RandomAccessFile.open0(Native
Method)` and `java.io.RandomAccessFile.open(RandomAccessFile.java:316)`. Those are facts
about the JDK's native file open, not about ij1, and nothing transcribed in Python can
produce them. So the cell is *unanswerable* in the sense
`tests/test_gel_analyzer.py` counts, and paying the `downloads` arm would move the row one
statement without making its recorded observable reproducible.

### 5a. [#500](https://github.com/aseeber/PyFiji/issues/500) paid it, and the prediction above is half wrong

Two sentences in §5 are predictions and one of them failed. *"Paying the `downloads` arm
would move the row one statement"* was wrong by fifty-five: the arm is `showDialog`'s second
statement and all 56 lines of that method turned out to be transcribable, so `ij1/avi_reader.py`
has the dialog now. *"Build it, and the next absence is the demuxer"* was right about the
statement and **wrong about the arm**.

`showDialog:529` is

    gd.addMessage("* Leave empty or set to 0 for reading to the end.\n   Also accepts
                   e.g. -5 to skip last 5 frames.", IJ.font10, Color.darkGray);

a **two-line** string, and `GenericDialog.addMessage` builds an `ij.gui.MultiLineLabel`
rather than a `Label` for such a message (`GenericDialog.java:794-795`). That is a `Canvas`
measuring its own lines, so its height is not a peer's and `ij1/generic_dialog.py` cannot lay
the dialog out. **A macro builds and disposes the dialog without laying it out**, so the
reference's arm sails past it and stops at `run:307`; a click does not.

So `File ▸ Import ▸ AVI...` now has **two doors with two stopping points**, and
`ij1/avi_reader.py` carries two sentences: `NOT_TRANSCRIBED_SENTENCE` is the click's and is
what `MENU_GAPS` hands the queue, and `DEMUXER_SENTENCE` is the macro's and is carried by no
label at all. `tests/test_import_rows.py::test_the_avi_rows_two_doors_are_two_different_statements`
drives both.

**Three things are worth taking out of this past the row.**

* **A mechanism in front of a dialog hides whether the dialog is buildable.** This row read
  as a 1,634-line wall behind a one-line gate for 169 tickets. It is a 56-line dialog, a
  one-line gate, one widget this port has no form for, and a 1,578-line wall.
* **#144's finding reaches refusals, not only cells.** *An invariant cell is one arm of two*
  is normally said of a measurement; here the two arms produce two different **mechanisms**,
  and `NeedsMechanism` is what a click gets, so the queue files the arm nothing measured.
* **A declared mechanism name was withdrawn inside the ticket that declared it.**
  `AVI_Reader's RIFF demuxer` went into `command_survey.MECHANISM_NAMES` and
  `mechanism_reach.SITES` on the reading in §5 and came out again when the row was driven.
  A site set cannot see which arm a row takes; `tools/mechanism_reach.py`'s own closing note
  says so, and this is the second #500 entry it decided.

## 6. What the seven cost, and the two numbers that disagree about it

**Zero new mechanism names.** Four refusals, four names, and every one of them was declared
by somebody else's ticket: `ij.io.FileOpener` (#305, one row until now), *a non-image
top-level window* (which `utilities-rows.md` §6 says `MECHANISM_NAMES` *"has declared since
the queue existed"*, and whose site set has spelled `ij.text.TextWindow` since #321 added it
for `Threads`), and — since [#500](https://github.com/aseeber/PyFiji/issues/500) — `ij.gui.MultiLineLabel` (#239, by way of
`ij1/compiler.py`), where it was `IJ.getDirectory`'s unbuilt arms (#158) before that.
`tests/test_import_rows.py` §6 asserts that from the registry in both directions: the
four names, and that each is also named by a row outside this submenu.

**The claim survived #500 and the reason it survives is not the reason it was written.**
#331 argued that `AVI...` cost nothing because the arm in front of it was already named;
#500 built that arm and the row landed on a *different* pre-existing name, which nothing in
the argument predicted — see §5a.

**It did not survive #507 or #510, and the two failures are the same failure.** Both tickets
built the thing a row was said to wait on, drove the row, and found it stopping somewhere
else: `AVI...` landed on `AVI_Reader's RIFF demuxer`, a name no other row uses, and
`TIFF Virtual Stack...` landed on `TiffDecoder.getTiffInfo`, likewise. So this submenu now
owns two names outright. The claim was never about the submenu — it was about **how well a
refusal sentence written from a reading predicts where the code stops**, and three of its
four refusals have now been driven and two of the three moved.

Read against #321's entry, the two submenu tickets are the same unit at opposite ends of its
price: eight rows and one new name there, seven rows and none here. What separates them is
not the classes — unrelated in both cases — but **where the row stops**. Seven of #321's
eight stop at a window nothing else in the tree had reached from a backlog row; all four of
these stop at a door another row was already queued behind.

**The backlog moves by three where the destination moves by seven**, and both are right.
`destination_check.py` reads seven rows discharged; `command_survey --pane backlog` goes
260 → 257, because a `NeedsMechanism` row stays in the backlog by design
([#147](https://github.com/aseeber/PyFiji/issues/147)'s precedent). #331's own body warned
about this pair — *do not read the backlog count as the oracle* — and this is that sentence
from the end where the two disagree.

`BACKLOG_GROUPS` does not move at all. `File > Import @ invariant` still keys a group,
because `Results... ` and `Table... ` are `ij.plugin.SimpleCommands`' rows in this submenu
and refuse on mechanisms of their own; a group empties when nothing in it is unbuilt *or*
waiting, and this submenu is still waiting.

The three pins in `tools/` that moved: `port_barrier` 144 → 151 modules, 172 → 178 refusing
defs, 39 → 43 whole-body refusals; `silent_arms` 84 → 85 exposed rows; and
`mechanism_reach`'s calibration, re-derived — see §7 for why that one moved at all.

## 7. Two measurements this ticket took by accident

**The charset `FileReader` decoded with, off a sibling row's cell.** `TextReader`'s walk
treats characters above 255 as word characters where 128..255 are whitespace
(`:109`), so the charset changes the word counts it computes over a binary file — and
`Text Image... `'s own cell cannot say which charset it was: `windows-1252`, `ISO-8859-1` and
`UTF-8` all reach `Line 2 is not the same length as the first line.` over those 224 bytes,
differing only in `width` (4, 3 and 6), which the cell does not record.

The row that does say is `Stack From List...`. Its cell echoes the file's first line into the
Log, and `command-effects.tsv:56` holds `þ` (U+00FE), `’` (U+2019) and a non-breaking space
(U+00A0) where the file's bytes are `0xFE`, `0x92` and `0xA0`. **U+2019 for `0x92` is
windows-1252's mapping and no other candidate's** — `ISO-8859-1` gives U+0092 and `UTF-8`
gives U+FFFD. `text_reader.REFERENCE_CHARSET` is that reading, `open_text` uses *this*
platform's default because that is what `FileReader` does, and
`tests/test_import_rows.py` §5 asserts the three codepoints.

**A hole in `mechanism_reach`'s call graph, found by the smallest class in the ticket.**
`tools/mechanism_reach.py --check`'s `second-reading:` clause went red: the port said
`Text File... ` waits on a non-image top-level window and the `sealed` walk ruled the row
out. `ij.plugin.TextFileReader` had **no outgoing edge in the graph at all** — its one
statement is `new ij.text.TextWindow(...)`, spelled with the package because the class is
never imported, and `_NEW` was anchored on an upper-case name straight after `new`. A class
with no edges is ruled out of every mechanism by every walk that follows edges, which is why
the fix moves `method` 421 → 422 and `guarded` 420 → 421 **uniformly across all 28
mechanisms**, and moves `a non-image top-level window`'s `partial` and `sealed` by one each.

That clause has now found a missing edge twice and a wrong ruling never (#321's `super(` was
the first). Both times the row that found it was a class whose whole job is its constructor.

## 8. What is not done

* ~~**`ij.io.FileOpener` is two rows nearer paying for itself and no nearer being paid.**~~
  **Paid by [#510](https://github.com/aseeber/PyFiji/issues/510)**, and the bullet's own
  prediction held in both halves: what it needed was *"`FileOpener.open`/`openImage` plus
  `ij.io.ImageReader`'s pixel arms"*, which is `ij1/file_opener.py` and
  `ij1/image_reader.py`; and `Raw...`'s cell really was the cheapest possible grader —
  `tests/test_import_rows.py` §7 reproduces `img.px=cc6a9b5d` and also asserts, pixel for
  pixel, that the plane is the file's 224 bytes followed by 261,920 zeros. What it was wrong
  about is `TIFF Virtual Stack...`: that row needs the `FileInfo[]` **instead of** the class
  and not *as well as* it, because it stops above `FileOpener` rather than at it. That array
  is still owed and is now the row's declared mechanism.
* ~~**`ij.VirtualStack` is the absence behind the absence**, on three rows and one
  static.~~ **Half-paid by [#581](https://github.com/aseeber/PyFiji/issues/581)**, and the
  half is the finding. `ij1/virtual_stack.py` is that class's **flat** half —
  `nSlices`, `bitDepth`, `indexes`, `translate`, `isVirtual`, `setIndexes` and the eleven
  one-line methods over them — which is everything
  `ij.plugin.FileInfoVirtualStack` inherits and nothing it overrides. The three sites above
  that are *not* `FileInfoVirtualStack.open:120` all want the **names** half,
  `getProcessor:149-232`'s second arm, because `ImportDialog.openImage:198`/`:212` and
  `Raw.openAllVirtual:62` all arrive with a **directory of files**. So one class, two
  unrelated halves, and the four sites split three-to-one across them — which is why all
  three surviving refusals were re-pointed from the bare class name to the method:
  `tools/claim_audit.py` resolves a claim at the granularity it is made at, and a bare class
  name the tree now transcribes reads as a debt already paid.
* **`ij.plugin.AVI_Reader` needs a specimen before it needs a transcriber**, and §5 is the
  argument. A ticket for it should commission an AVI reference the way ADR 0012 commissioned
  `tiff_reference.js`, and should expect the two-frame stack trace in the existing cell to
  stay unanswerable whatever it builds.
* **`XY Coordinates... ` builds a selection PyFiji cannot hold.** `roi.Roi` carries the
  polygon family's vertices as integer tuples, so the float branch (`XY_Reader.java:47`,
  `PolygonRoi(float[], float[], …)`) has no store at all and the integer branch has no
  constructor. Both arms refuse by name inside a built row, which is `folder_opener.run`'s
  shape; the row's cell reaches neither.
* **`ListVirtualStack`'s stack half is five method bodies nothing can call.**
  `getProcessor`, `getSliceLabel`, `deleteSlice`, `reduce` and the `showDialog`/
  `convertToRealStack` pair are `ij.VirtualStack`'s interface, and transcribing them without
  the superclass would be a class with those methods and no stack behind them.
* **`src/pyfiji/ij1/__init__.py`'s prose census names fewer than half the package**, and this
  ticket adds seven modules to the half it does not name. Derived rather than counted:

  ```bash
  .venv/Scripts/python.exe -c "import io,pathlib; init=io.open('src/pyfiji/ij1/__init__.py',encoding='utf-8').read(); mods=[p.stem for p in pathlib.Path('src/pyfiji/ij1').glob('*.py') if p.stem!='__init__']; print(len(mods), sum(m not in init for m in mods))"
  ```

  It answered **123 modules, 61 unnamed** on the commit that landed this ticket, six of the
  seven new files among them — `raw` is the exception and only because the word appears in
  that docstring for other reasons, which is itself a reason not to read this figure as an
  index. [#351](https://github.com/aseeber/PyFiji/issues/351) ruled that adding a line per
  ticket would hide the lapse rather than fix it, and every ticket since has moved the number
  and not the census. It wants its own ticket; the derivation above is what that ticket
  should start from rather than from any list written down here.
