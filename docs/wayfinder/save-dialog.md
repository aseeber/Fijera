# `ij.io.SaveDialog` — the chooser eighteen labels stopped at

[#482](https://github.com/aseeber/PyFiji/issues/482). The second-largest entry of the
mechanism queue, paid in one commit, and the first name in
`command_survey.MECHANISM_NAMES` retired for being **paid** rather than renamed.

Modules: `src/pyfiji/ij1/save_dialog.py`, `src/pyfiji/ui/save_dialog.py`.
Test: `tests/test_save_dialog.py`. Row witness: `File ▸ Save As ▸ Tiff...`.

---

## 1. The ruling on the GUI arm

> **The AWT arm is built on Qt and `jSave` refuses by name**, which is `ij1/open_dialog.py`'s
> ruling applied to the same preference bit in the same process.

`SaveDialog.java:33` and `:51` fork on `Prefs.useJFileChooser` — the **identical field**
`OpenDialog.java:48` reads. [#61](https://github.com/aseeber/PyFiji/issues/61) measured it
clear on the target install at three moments of one launch
(`docs/wayfinder/open-dialog-env.tsv`) and drove `File ▸ Open...` through the click path to a
`java.awt.FileDialog`, which Windows named from the other side as class `#32770` with a
`SHELLDLL_DefView` descendant: the shell's own common dialog
(`docs/wayfinder/open-dialog-win32.tsv`). Forced the other way in the same launch it gave a
`SunAwtDialog` with **no child window at all**, which is Swing painting itself.

That measurement is about the *bit*, not about `OpenDialog`, so it carries across unchanged.
The alternatives and why they lost:

- **Refuse both arms by name** and leave the eighteen labels in the queue. Rejected: the
  ticket's landing rule needs a row that runs, and refusing a chooser whose reachable half is
  169 lines of string work would be refusing the cheap half of the cheapest mechanism left.
- **Build the Swing arm too.** Rejected for `open_dialog.j_open`'s reason: `JFileChooser` is
  Java painting its own widgets, so reproducing it is a surface in the class of the native
  menu bar, and the measured install never reaches it.
- **Build the AWT arm without a `ui/` half** — i.e. a `show_listener` that a test substitutes
  and an application never fills. Rejected: that is a stub with a seam drawn round it, and it
  would have turned five rows green in the survey while a real click raised.

`ui/save_dialog.py` is fourteen statements for the reason `ui/open_dialog.py` is: on Windows
neither AWT nor Qt draws a native file dialog — the shell does — so the two toolkits converge
on one window and the appearance is free. The one difference from the reading side is the
mode: `FileDialog.SAVE` (`:192`) against Qt's `getSaveFileName`, and what the mode buys is the
**shell's own overwrite prompt**, which is why ij1's only overwrite dialog on this path is the
macOS one at `:217-227`.

**What would overturn this**: `Prefs.useJFileChooser` reading **true** at
`SaveDialog.java:33` on the target install. It is `prefs.JFILE_CHOOSER_BIT` and the reading is
in `docs/wayfinder/open-dialog-env.tsv`. If it ever does, the built arm is the wrong one and
`j_save`'s refusal becomes the row's answer.

---

## 2. What the class turned out to be

Five findings, none of which survive summarising as *"a file chooser"*.

1. **Both constructors return before anything is built when `isMacro()` answers** (`:28-29`,
   `:48-49`) — an early `return` from the constructor, where `OpenDialog`'s macro arm is an
   `if` around the dialog. So the object a macro gets back has had `title` and `ext` written
   and nothing else. This is why `tools/command_effects.js` could record a cell for all
   eighteen of these rows with no person at the keyboard.

2. **The macro key is one word, and all seven titles share it.** `Macro.getValue` trims its
   key at the first space and lower-cases it (`Macro.java:159-168`), so `Save As`,
   `Save as Tiff`, `Save Selection...`, `Save Coordinates as Text...`, `Save as Text`,
   `Save as AVI...` and `Save Plugin, Macro or Script...` all look up **`save`**. A macro
   cannot steer one of these choosers without steering every one it opens, and the two entry
   points into the class — `SaveDialog.getPath`'s literal `"Save As"` and `FileSaver.getPath`'s
   `"Save as "+type` — are indistinguishable by key despite differing by six characters.
   *Two modules carried the opposite claim in prose before a test asked.*

3. **The two constructors differ by three statements, not by their signatures.** `:30` reads
   `OpenDialog.getDefaultDirectory()` and `:38-39` writes it back on success; `:32` and `:37`
   put the title on the status bar and clear it. The four-argument constructor (`:45-56`) does
   none of it, so a caller who names the directory moves nothing in the application.

4. **`:40` and `:55` have no null guard and Java prints `null`.** The last statement of each
   constructor is `IJ.showStatus(title+": "+dir+name)`, reached on the GUI arm whatever the
   dialog returned. Cancel a save and the status bar reads `Save as Tiff: C:\…\null`.
   `OpenDialog` clears its status at `:52` instead and never prints either field.

5. **The two siblings repair the same Windows bug differently.** `OpenDialog.open:174-175`
   rewrites every `/` to `\` unconditionally; `SaveDialog.save:196-202` asks for
   `getCanonicalPath()` and **only when the directory exists**, swallowing the `IOException`
   when it does not. Same bug, same author, two answers, and the stored directory both classes
   read is one `OpenDialog` static.

And one inside the class that is really two methods arguing: **`setExtension` splits on the
last dot (`:84`) and `noExtension` on the first (`:240`)**, eight lines apart, asked in that
order at `:208-211`. `a.bcdefgh` is extensionless to both and gains `.tif`; `my.file.tif` is
extensionless to the first and extended by the second, and survives only because `.tif` is
replaced by `.tif`. The third arm is the digit rule at `:86-87`, where `image.001` *gains* the
extension instead of losing its own.

---

## 3. Where all eighteen labels went

Read off `command_survey.live_refusals()` after the landing. The queue's count for this name
fell by exactly its own eighteen and by nothing else.

| Destination | Labels | Why |
|---|---|---|
| **runs** (4) | `Tiff...`, `Selection...`, `XY Coordinates...`, `Results...` | the chooser was the only gap, and each module's refusal sentence had said so |
| **`an unbuilt arm`** (1) | `AVI... ` | reaches `write_image` and stops at `ARM_GAPS["flatten"]` |
| **nine encoder names** (10) | `Gif...`, `Jpeg...`, `Text Image...`, `LUT...`, `Raw Data...`, `ZIP...`, `BMP...`, `PNG...`, `PGM...`, `FITS...` | one statement further down `FileSaver`, at the class it dispatches to |
| **`ij.gui.MultiLineLabel`** (2) | `Save`, `Save XY Coordinates...` | a `GenericDialog` message with a newline in it, refused at layout |
| **`a menu bar that gains a row after the build`** (1) | `Install... ` | `:86`'s *second argument* is `Menus.getPlugInsPath()` |

That last name was **retired by [#515](https://github.com/aseeber/PyFiji/issues/515)**, which
built the row-level half of it; `Install... ` re-filed onto `a menu bar rebuilt and replaced
after the build` and did not move. **And that name was retired in turn by
[#529](https://github.com/aseeber/PyFiji/issues/529)**, which built the rebuild, and
`Install... ` re-filed onto `a plugins directory PyFiji may write into` and *still* did not
move: with `:97` built there is no transcription left at `:86` at all, only an undecided
question about writing into the measured install. The row of the table is left as #482 wrote
it, because it is a record of where that ticket's eighteen went.

Three of those five destinations needed no new vocabulary. The nine encoder names are new:
`ij.plugin.GifWriter`, `ij.plugin.JpegWriter`, `ij.plugin.BMP_Writer`, `ij.plugin.PNG_Writer`,
`ij.plugin.PNM_Writer`, `ij.plugin.FITS_Writer`, `ij.io.TextEncoder`, `ij.io.ImageWriter`
(two rows: `Raw Data...` and `LUT...`, a header-less pixel write and a 768-byte palette), and
`FileSaver.saveAsZip's ZipOutputStream wrap` — the one whose mechanism is a JDK type and whose
`mechanism_reach.SITES` node is therefore a substitute.

### 3a. Two rows did not go where their own sentences predicted

**`AVI... `** was the clearest prediction in the whole set: *"writeImage itself (:139-439) is
transcribed below, so the chooser is the whole of what this row waits on"*. Driving the row
after the chooser landed showed it was not. The effect reference's specimen carries an
**overlay** (`ovl=1:4,4,8,8`), and `AVI_Writer.writeImage:337-351` renders a showing overlay
through `setPositionWithoutUpdate` and `ColorProcessor(imp.getImage())` rather than through its
pixels — so the row reaches a refusal that was there all along and had never been reachable.
It leaves the queue without turning green, because what it waits on is two statements inside a
method this port transcribes: `executer`'s `UNBUILT_ARM` bucket, not a mechanism.

**`Install... `** is the other, and it inverts a correction. `docs/wayfinder/install-row.md`
§1 ruled that the row waits on the chooser at `PluginInstaller.java:86` and *not* on the menu
rebuild at `:97`, correcting #315's call-graph siting. The chooser is built and the row did not
move: `:86`'s **second argument** is `Menus.getPlugInsPath()`, the identical read `:67` and
`:76` refuse at on the two arms that skip the chooser. The gap was never *behind* the chooser;
it was *beside* it. All three arms of the destination fork now stop on one absence where they
stopped on two, and the mechanism is the menu rebuild after all.

A reading that is right about the statement and wrong about the argument looks identical to a
right one until somebody builds the thing it named.

---

## 4. The landing witness: `File ▸ Save As ▸ Tiff...`

#150's rule is that a mechanism ticket is not done until a row that refused before it now
runs, with its cell asserted. `Tiff...` is the pick, and it was pre-argued:
`writer.DIALOG_ARMS` gave `tiff` a `None` where the other ten carry a tail, on the reading that
its gap was **one** deep because `ij.io.TiffEncoder` has been here since #89.

Driven through `executer.run("Tiff...")` with the reference's own options string, on both
specimens, against `docs/wayfinder/command-effects.tsv:70`:

```
after_a = titles=second|o.tif; front=o.tif; files=o.tif:72503:a62a4922;s.tif:72223:249b9eb4;
          img.title=o.tif; img.chg=0; img.fi=<tmp>/o.tif|-
```

Five of the six terms are re-serialised by `command_survey.observable` and compared whole.
The sixth, `files=`, is **not in `command_survey.PRODUCED`** — one of the thirteen keys that
serialiser refuses by name — so it is derived in the test the way `command_effects.js:1247-1259`
derives it, and it is the strongest cell in the landing:

- **`o.tif` is Fiji's file byte for byte**: `72503:a62a4922` on specimen a and
  `199355:c20f095f` on b, where the digest is the first four bytes of a SHA-256.
- `s.tif` is **not** equal to Fiji's, and that is a pre-existing difference rather than this
  row's: `command_survey.precondition` writes the specimen with PyFiji's own TIFF writer, so it
  is 72832 bytes where Fiji's is 72223. The row never touches it, and the test asserts that
  rather than asserting equality it does not have.

The three other running rows are not graded against a cell here. `Selection...` and
`XY Coordinates...` have their own byte-for-byte references
(`docs/wayfinder/roi-writer-reference.tsv`, `xy-writer-reference.tsv`) which grade the write
below the chooser and always did. `Results...` **runs and writes nothing**, because
`command_survey.precondition` cannot produce the `rt=2` precondition
(`tools/command_survey.py:4266-4269` names it as the one term of thirteen it cannot answer):
ij1 fell through to `:38`'s chooser and wrote 21 bytes, and PyFiji returns `False` at `:31-32`
nine statements above it. That is a precondition this port cannot set, not a statement it has
not transcribed, and it is why the row is green and its cell is still ungradeable.

---

## 5. What building the chooser exposed

Three defects that could not exist while it refused, each found by running something rather
than by reading it.

1. **`Writer.run`'s signature was wrong and had been since #106.**
   `PlugInFilterRunner._call` invokes `run(plane, roi=…, mask=…, snapshot=…)`
   (`plugin_filter_runner.py:733`) and `Writer.run` took `(self, ip=None)`. No row had ever
   reached the runner — all eleven were `MENU_GAPS` — so the first click that did raised
   `TypeError`, which `Executer.run`'s `catch (Throwable)` swallowed into `IJ.log`. **The row
   ran, wrote nothing, and reported success.** `RoiWriter.run`, `XYWriter.run` and
   `AVI_Writer.run` had the same shape and were fixed with it.

2. **Eleven missing `if (path==null) return false` guards.** ij1 writes one after every
   `getPath` call (`:88-89`, `:350-352`, `:376-378`, …) and it is what a **cancelled** chooser
   does. PyFiji had dropped all eleven, and could, because `get_path` raised: a statement below
   an unconditional raise cannot be wrong. The first test to substitute a cancelling dialog got
   a `TypeError` out of `open(None, "wb")` where ij1 returns `False` quietly.

3. **A prose claim in two modules that no test had asked.** Both `save_dialog.get_path` and
   `file_saver.get_path` said the two entry points differ in the macro key a caller must write.
   They do not — §2's finding 2 — and the test written to demonstrate the difference is what
   found it.

An unreachable statement is not a transcribed one, and the eleven guards were the largest
single block of that in `file_saver.py`.

---

## 6. What moved, and what it cost

- **Vocabulary**: `command_survey.MECHANISM_NAMES` 38 → 46 (one retired, nine added);
  the live refusal count 137 → 132.
- **`mechanism_reach`**: `SITES` 38 → 46 nodes, asset re-derived (`--write`), `DIGEST` moved,
  `NARROW` 5 → 13 members, `SEALED_KEEPS` re-pointed from `Tiff...`/`ij.io.SaveDialog` to
  `Gif...`/`ij.plugin.GifWriter`, and `DERIVES`' `Tiff...` citation likewise.
  **Seven of the nine new names needed substitute nodes**, because `FileSaver` reaches six of
  the encoders by *name* — `IJ.runPlugIn("ij.plugin.GifWriter", path)` — and a call graph built
  from source cannot follow a string to a class. The first spelling used the encoders' own
  `run` methods and the walk answered *"no path on this arm"* unsealed for six of nine; the
  `second-reading` clause fired at a reading that was blind rather than at a port that was
  wrong.
- **`port_barrier`**: 242/288/98 → 244/286/95. The first commit to move `REFUSING_DEFS`
  **down** while adding modules: two files arrived and eleven refusals left, because a chooser
  is not one refusal, it is the reason eleven other functions had one.
- **`claim_audit`**: fourteen stale claims across `docs/`, `src/` and `tests/`, each
  re-pointed or put in the past tense; `TRIAGE_ADMITS`/`TRIAGE_CEILING` moved, which is the
  first time that census has risen because a mechanism was **paid**.
- **`prefs`**: one new key, `RESULTS_EXTENSION` (`.options.ext`), which
  `MeasurementsWriter.java:39` reads as the chooser's third argument.

### 6a. The bare-class control that went with it

`claim_audit.live_mechanisms` splits a mechanism value on its last dot **only when the value
has no space in it**, so that a sentence does not put `java:131-134)` into an exemption set.
`Tiff...`'s value — the bare string `ij.io.SaveDialog` — was the **last input in the whole
table of that shape**, and `writer.DIALOG_ARMS`' comment had said three tickets earlier that
giving it a sentence *"would leave that branch matching nothing at all"*. The row ran instead,
which removes the value the same way. The branch is now exercised by a planted value in
`tests/test_claim_audit.py` rather than by whatever the tree happens to hold, which is what it
should have been in the first place.
