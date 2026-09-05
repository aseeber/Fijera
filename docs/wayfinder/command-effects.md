# What every ij1-backed menu row changes, and so how much evidence it owes

Regenerate with `tools/command_effects.js` inside Fiji, read back with
`tools/command_survey.py --pane tier`. The two TSVs beside this file are the
measurement; everything below is read off them.

**That script has a second entry, and this file is not its output.** With
`build/rd155/redrive.txt` present it re-drives a named row list with ij1's `Recorder` open and
halts before the reference walk — [#155](https://github.com/aseeber/PyFiji/issues/155)'s
measurement of the *other* arm of the fork §"the dismisser's `dlg=` column" describes. Its tables
are `recorded-defaults.tsv` and `recorded-macros.tsv`, and it is in that file rather than a new one
so both observables come from the same `snapshot`, `compare` and `reset`. See
[`recorded-defaults.md`](recorded-defaults.md).

[ADR 0014](../adr/0014-evidence-tiers.md) decided that a command's evidence tier is
**measured, not assigned**: run every row against two specimens chosen to disagree, and
an observable identical on both is *invariant* — its evidence is this file — while one
that differs owes a purpose-built reference. This is the instrument, and the ADR's own
closing note is the thing to hold onto while reading: *any number quoted for the split
before it runs is an estimate.* Several were, including three of the ticket's own.

## Where the line falls

ADR 0014 refused to guess this and was right to: the estimate available before the run was
105 rows specimen-dependent by interface, 43 network dispatch, **288 unknown**. Read the
live numbers out of the reference rather than from here —
`python tools/command_survey.py --pane tier` prints them — but as measured:

| | labels | rows |
| --- | --- | --- |
| **invariant** — evidence *is* this file | **256** | **269** |
| **specimen-dependent** — owes a purpose-built reference | **161** | 166 |
| not measured — 4 excluded, 1 timed out | 5 | 1 |
| | **422** | **436** |

By outcome: 351 `OK`, 54 `THREW`, 12 `NO INSTRUMENT`, 4 `NOT RUN`, 1 `TIMED OUT`.

**Roughly three rows in five are invariant.** The interface cross-tab shows why the
estimate was low: `PlugIn` splits 224/80 rather than being uniformly cheap, and all 9
`PlugInFrame` rows are invariant because opening a window does not depend on what is in the
image.

### The queue

A ticket is one submenu at one tier ([ADR 0014](../adr/0014-evidence-tiers.md)), so the
submenu ranking in the same pane *is* the backlog. Its head:

| rows | inv | spec | classes | submenu |
| --- | --- | --- | --- | --- |
| 37 | **37** | 0 | 1 | `File ▸ Open Samples` |
| 25 | 21 | 4 | 6 | `Edit ▸ Selection` |
| 19 | 17 | 1 | 12 | `Edit ▸ Options` |
| 14 | 13 | 1 | 1 | `Image ▸ Lookup Tables` |
| 12 | 12 | 0 | 11 | `File ▸ Import` |
| 13 | 12 | 1 | 2 | `Image ▸ Overlay` |
| 13 | 10 | 3 | 9 | `Plugins ▸ Utilities` |

The top row is [#44](https://github.com/aseeber/PyFiji/issues/44), and it is exactly as that
ticket hoped: **37 rows, 37 invariant, one class.** The two after it are the next candidates,
and `Image ▸ Lookup Tables` is the sleeper — 13 invariant rows on a single class, which the
inventory's leverage ranking did not surface because the class backs only those rows.

**17 of 155 classes span both tiers**, which is the measured form of ADR 0014's argument
that the class cannot be the ticket unit. `SimpleCommands` is 23 invariant against 3;
`filter.ImageMath` is 3 against 16.

## Four premises the run moved

**422 labels, not 436 rows.** `Menus.getCommands()` is keyed by *label* and
`Executer.runCommand` looks the label up in it, so two menu paths sharing a label are one
command and running it twice measures the same thing twice. 14 labels sit at two paths —
**10** of them the image right-click popup repeating a `Plugins`, `Image` or `Edit` row, plus
`Plugin`/`Plugin Filter`/`Plugin Frame`/`Plugin Tool` in both `Plugins ▸ New` and
`Help ▸ Examples ▸ Java`. The `paths` column carries every path, so nothing is lost.

**Corrected by [#169](https://github.com/aseeber/PyFiji/issues/169): the count was 12 and is
10, and the last four are not one command at two paths.** `Executer` is built from
`getActionCommand()` (`ImageJ.java:358`, `:383`), and `Menus.addExample` sets that to the
script's *filename* (`:406-411`) — so `Help ▸ Examples ▸ Java ▸ Plugin` sends
`My_Plugin.java` and is a different command from `Plugins ▸ New ▸ Plugin`, which sends
`Plugin`. Those four rows share a *label* and nothing else. The consequence is in this
table rather than in the prose: the `paths` column of those four rows names a second path
the run never drove, so four paths read as covered and are not. `Editor.openExample` is what
answers them, off `Executer.runCommand`'s fourth rung, and no class column names it.
Filed against [#192](https://github.com/aseeber/PyFiji/issues/192), which asks whether a
join's key is a key.

**Four rows are irreducible, not one.** Two were found by reading and two by running.

| row | why it cannot be driven |
| --- | --- |
| `File ▸ Quit` | ends the JVM |
| `Help ▸ Update ImageJ...` | under macro options its dialog is not shown and `getNextChoice()` returns `versions[0]`, so it calls `Prefs.savePreferences()`, writes a downloaded jar **over the running `ij-1.54p.jar`** and `System.exit(0)` (`ImageJ_Updater.java:78-87`). The file keeps its name and changes its build. |
| `File ▸ Print...` | `Printer.java:73` is `if (IJ.macroRunning() \|\| pj.printDialog())` — the door that suppresses dialogs *removes the confirmation a click gets*, and `pj.print()` then submits a job to the configured printer. It also hung: a print-to-PDF driver's native save dialog is not a `java.awt.Window`, so it is the one modal surface this instrument cannot reach. Recorded `TIMED OUT` at 303 s before being excluded. |
| `Edit ▸ Options ▸ Reset... ` | see below — the sharpest finding in the run |

**`Refresh Menus` is *not* excluded.** It is `ImageJ_Updater` at `arg=menus` and takes the
`updateMenus()` early return, which is why the exclusion is keyed on class *and*
argument rather than on a label.

## The reading that measurement overturned

`Prefs.savePreferences()` has exactly **two** call sites in the whole v1.54p tree —
`ImageJ.quit()` (`:864`) and `ImageJ_Updater` (`:78`). With `Quit` and `Update ImageJ...`
excluded and every script exiting through `Runtime.getRuntime().halt(0)`, a rewrite of
`IJ_Prefs.txt` therefore looked *unreachable*, and this repo has said so since
[ADR 0011](../adr/0011-preferences.md).

It is not. **`Edit ▸ Options ▸ Reset... ` does not write the file; it arms a flag that any
other exit path fires.** `Options.reset()` calls `IJ.showMessageWithCancel`, which is a
`GenericDialog` and so is OK'd silently under macro options, and that sets
`Prefs.resetPreferences()` (`Prefs.java:547`). The flag then sits there. Later in the same
launch the JVM went down through `ImageJ.windowClosing` → `quit()` (`ImageJ.java:665-669`)
→ `savePreferences()`, which with the flag set does `f.delete()` (`Prefs.java:527-531`).
`~/.imagej/IJ_Prefs.txt` was gone. It was restored byte-for-byte from the backup taken
before the launch.

**Its recorded observable was `-`. Nothing moved.** That is
[ADR 0014](../adr/0014-evidence-tiers.md)'s fifteenth-caution shape in its purest form: an
effect with no observable reads as a row that does nothing, and this one arms the
destruction of the artefact every measurement in this repo rests on. It is the strongest
argument the run produced for two standing rules — that `NO INSTRUMENT` must be a
*published* outcome rather than a silent omission, and that the backup-and-verify around
every launch is the **assertion**, not the precaution. It is what caught this.

`halt(0)` protects the exit this script controls and no other.

## The instrument

`IJ.run(label, options)` is the door, and it is the macro layer's own entry point rather
than an impersonation of it: it sets `Macro.setOptions` for the calling thread, renames
the thread `Run$_*` (which is what `Macro.getOptions()` tests, `Macro.java:89`), sets
`macroRunning` — which is what stops `ImageWindow.close()` prompting to save
(`ImageWindow.java:426`) — and runs `Executer` on *this* thread rather than a new one
(`IJ.java:325-326`), so the command is joinable and can be timed out.

Its one hazard is `convert()` (`IJ.java:343`), a 53-entry rename table that would silently
redirect a row to a different command. **It rewrites none of the 422**: every key is an
old name and 52 of the 53 targets are current menu labels. One door serves every row.

### The two specimens

| | A | B |
| --- | --- | --- |
| type | 8-bit | 16-bit |
| size | 64 × 64, square | 96 × 64, non-square |
| slices | 17, odd | 16, even |
| content | slice 1 holds the global extremes, and 127/128 | slice 1 confined to 61000–62999, so it holds neither extreme; the stack reaches 65535 |

Four rules with somewhere to show, and the two disagree on each: a rounding rule, a
display-range fallback, an overflow, an axis transposition. Both are written by ij1's own
`FileSaver` and reopened through ij1's own `Opener`, so the input is a file ij1 authored.

**Both are opened from a file called `s.tif` in the same directory.** If they were `a.tif`
and `b.tif`, every observable carrying a title would differ between the passes for a
naming reason, and `Image ▸ Duplicate...` would read as specimen-dependent because its
output is `a-1.tif` on one pass and `b-1.tif` on the other.

### The precondition, and why it is a column

`Edit ▸ Selection ▸ Select None` on a freshly-opened image is null → null, and "nothing
moved" then reads as *this row does nothing* — false, and worse than a missing measurement
because it arrives with evidence. So before every row: a stack window frontmost at a
known magnification and slice 1, a rectangular ROI at 32,32,16,16, an overlay holding one
ROI, a threshold, an undoable edit just performed, a clipboard, a file backing on disk, a
`ResultsTable` with two rows, and a second window. Then the whole thing is printed beside
the observable, per pass.

Two terms are specimen-relative and cannot be otherwise — a threshold in raw values means
nothing across an 8-bit and a 16-bit image, and neither does a pixel edit. The *rule* is
fixed (20% and 78% of the specimen's own range) and the resolved numbers are in the
column, where a reader can see them.

## The observable, the after-side, and why they are different columns

A first pass over twelve rows classified **every one of them** specimen-dependent,
`Edit ▸ Undo` and `File ▸ Open...` included, which cannot be right. Three causes were the
instrument and one was a distinction the ticket had not drawn.

**A before-value belongs to the precondition, not to the effect.** `Open...` changes the
front image from the specimen to `o.tif`, so every front-image field reads `64>8` on one
pass and `96>8` on the other: the *after* values agree exactly and only the *before*
values differ, because the precondition differs by construction. So `obs` is the
observable — the readable diff `field=before>after`, and what a person reads — and
**`after`** is its after-side alone, which is what the tier compares.

> **And `File ▸ Open...` is built as of [#61](https://github.com/aseeber/PyFiji/issues/61)**,
> which makes it the second row to check that distinction from PyFiji's side rather than
> from the sweep's — the row whose confusion the paragraph above was written about now
> matches its own cell, 21 keys on both specimens
> ([`open-dialog.md`](open-dialog.md) §6). Two things about that are worth carrying:
>
> * **The specimen needed no file.** `o.tif` is built from arithmetic in the generator
>   (`command_effects.js:1148-1153`, an 8×8 `ByteProcessor` at `x*8+y`), so `img.px` is a
>   digest over 64 values this repo can rebuild. A row whose specimen is *derivable* is far
>   cheaper to assert against than one whose specimen is a download.
> * **The row is measurable at all only because of `OpenDialog`'s macro arm.** `:37-45`
>   reads `path=` out of the options before showing anything, so the sweep's own
>   `IJ.run(label, "path=…")` never opened a dialog. What the cell measures is the
>   *opening*; which dialog Fiji would have shown is a separate measurement, and
>   [`open-dialog.md`](open-dialog.md) is it.

> **Corrected by [#49](https://github.com/aseeber/PyFiji/issues/49).** This paragraph
> used to say `obs` was *"what PyFiji will be asserted against"*, and the first row to be
> asserted showed why it cannot be: `obs` carries a before-value, the before-value is the
> precondition's, and PyFiji's precondition is a reproduction rather than the same
> object. `after` is what a transcription can be held to, and it is what
> `tests/test_bat_cochlea_volume.py` compares — the two halves of the sentence had the
> right distinction and the wrong assignment.

**The after-side is taken over the union of the fields *either* pass moved.** "Did not
move" and "moved to the value it already held" are the same outcome and not the same
diff: `o.tif` is 8-bit, so `img.bd` moves on the 16-bit specimen and stays put on the
8-bit one while both end at 8. Comparing changed-field sets calls that
specimen-dependent; comparing after-values over the union calls it invariant, which is
what it is.

The column is `after` and not `eff`, because in [`CONTEXT.md`](../../CONTEXT.md)'s glossary
an **effect** is *everything* a command changes and an **observable** is the part of it
this reference can see — so a column named for the broadest term in the vocabulary while
holding the narrowest projection of it would be read exactly backwards.

### Asserting a cell from PyFiji's side, and the one field that is not a read

[#49](https://github.com/aseeber/PyFiji/issues/49) built the other end of this reference —
`tools/command_survey.py`'s `precondition` and `observable` — and two things about it are
worth having written down here rather than only in the tool.
[#50](https://github.com/aseeber/PyFiji/issues/50) then drove eleven cells through it, of
between 21 and 26 keys each, and needed nothing new from either.

**Every field in a cell but one is a read. `img.win` is a calculation.**
Every other key asks PyFiji a question it can answer directly; `img.win` is
`java.awt.Window.getBounds()`, the **decorated AWT frame** on the two-monitor desktop this
reference ran on, and PyFiji's own image window is frameless. So there is nothing to read.
What is reproduced instead is ij1's arithmetic — `ImageWindow`'s cascade statics, its
small-image margins and `ImageLayout.preferredLayoutSize` — in `ij1/image_window.py`, and
the *origin* it starts from is a second measurement: `dialogpos-env.tsv` recorded the
ImageJ frame at `1552,0 625x116`, and `xbase, ybase = ijBounds.x, ijBounds.y + height + 5`
turns that into the `1552,121` this reference's env row records ij1 deriving for itself.
Five measured cases close with residual 0, three from
[`stackwin-geometry.tsv`](stack-window.md) and two from this file's own cells.

**The precondition reproduces eleven of its thirteen terms and names the other two.**
`clip=16x16` needs `ImagePlus.getClipboard` and `rt=2` needs a `ResultsTable`; PyFiji has
neither, so both read `none` on that side and the test asserts that **exactly** those two
differ. Emitting the reference's literals to make the string match would be this file's
own fifteenth-caution argument with the evidence pointed the other way. The nine
specimen-relative terms — the threshold at 20%/78% of each specimen's range, the pixel
edit — come out of the formula rather than out of the column, which is what makes them
evidence.

One encoding worth knowing before comparing anything against these columns: **every
numeric cell was built by JavaScript string concatenation**, so a Java `double` was
auto-converted to a JS number first and an integral one printed without a decimal point.
`img.dmax=255`, never `255.0`.

### Four more sources of false divergence, all removed

**`.recent.command*` is the harness watching itself.** Fiji installs an
`Executer.CommandListener` that writes the label just run into the preferences, so every
row showed a `prefs` diff whose *value* was the previous row's label — a function of run
order, and different between the two passes by definition since pass A always runs first.
Those keys are dropped from the dump and counted in the env table. Nothing else is
dropped: the rows that write a real preference still show it, named.

**A window's position is preference-mediated, and resetting the class's statics does not
fix it.** `ImageWindow` cascades from `xbase`/`ybase`/`xloc`/`yloc`/`count`
(`ImageWindow.java:41-45`), and clearing all of them by reflection still left the same
command placing its output 24,16 px further along on every pass. The origin is not a
static: `setLocationAndSize` reads `Prefs.getLocation("image.loc")` (`:164`) and
`ImageWindow.close()` **writes it back** (`:458`). A four-pass probe showed `xbase`
tracking it exactly — 1552 → 1576 → 1600 → 1624. The preference is now pinned before every
row, to a value derived from ij1 itself: the key is removed, one window is opened so
`setLocationAndSize` takes its `loc==null` branch, and whatever it computes is frozen.

**Preferences are part of the precondition.** A finished run showed **14 of 174
specimen-dependent rows differing only in the `prefs` term**, and every one read
`(+some.key=…)` on pass A and `-` on pass B. The reason is one-directional and has nothing
to do with the specimens: pass A always runs first, so a key it *creates* already exists
when pass B writes the same value, and a created key is a delta while an unchanged one is
not. `Edit ▸ Options ▸ Input/Output...`, `Plugins ▸ Utilities ▸ Monitor Memory...` and
`Image ▸ Adjust ▸ Canvas Size...` are three of the fourteen. `Prefs.ijPrefs` is now
snapshotted at startup and restored before every pass — mutated in place, never replaced,
because `Prefs.props` is `new Properties(ijPrefs)` (`Prefs.java:208`) and swapping the
object would sever that.

**`OpenDialog.defaultDirectory` is a static pass A can move.** It also holds the last
directory a *person* opened a file from, so pinning it to the working directory is a
redaction measure as much as a determinism one.

**The gap that remains, stated rather than hidden.** ij1 caches many preference values in
**statics** that are read instead of the table — `Prefs.blackBackground`, `IJ.debugMode`
and their kind. Restoring the table does not restore those, so a row that sets one
(`Edit ▸ Options ▸ Fresh Start` sets `blackBackground`) still reaches the pass after it.
Doing better means reflecting over every public static on `Prefs`, which is a different
measurement.

## Two controls, answering different questions

`<no command>` runs the precondition and nothing else, so whatever it moves is drift in
the reset and every other row's observable is contaminated by exactly that much. It moves
nothing.

`<unrecognised command>` sends a label no command table has through the whole harness —
the `Run$_` thread, the options string, `macroRunning`, `Executer`'s dispatch chain and its
error path — so what *it* records is the harness's own footprint, made visible instead of
assumed absent. Both passes record it identically.

`--check` fails if either control stops holding.

## Dialogs: an always-on dismisser, and one surface it cannot reach

Macro options are necessary and not sufficient. `GenericDialog.show` calls `dispose()`
under them and every `getNext*` reads the options string (`:1509-1512`), so most dialogs
never appear — but `OpenDialog(title, dir, name)` checks only a *title*-keyed option with
**no `path=` fallback** (`:64-77`), `DirectoryChooser` the same, and `YesNoCancelDialog`
has no macro escape at all.

So a daemon polls `java.awt.Window.getWindows()`, records each showing `Dialog` and
cancels it through its own button — Cancel, then No, then OK, because a cancel does the
least. It runs for the whole launch and not just around a command, because the
*precondition reset* can prompt too: closing a Results window that holds rows asks
"Save N measurements?" (`TextWindow.java:353`), and that guard tests `IJ.macroRunning()`,
which is false outside `IJ.run`.

This turns a hang into a measurement, which is better than ADR 0014 expected: a row whose
only effect is a message dialog records `dlg=MessageDialog["About Plugins" Submenu]`
rather than timing out. A native `java.awt.FileDialog` has no reachable button, so it is
hidden and disposed, which every ij1 caller reads as a cancel — `Plugins ▸ Macros ▸
Install...` records exactly that.

The gap is **native OS dialogs**, which are not `java.awt.Window`s at all. `File ▸ Print...`
is the only row in the tree that reaches one, and it is excluded.

**And the dismisser's `dlg=` column turned out to be the evidence for a claim nobody had made**
([#144](https://github.com/aseeber/PyFiji/issues/144)). Nine of these 424 rows carry a `dlg=` and
**none is a "Process Stack?" dialog** — which by itself is an absence, until you notice that
`Open Next` recorded `dlg=YesNoCancelDialog[(Fiji Is Just) ImageJ]`. `NextImageOpener`'s
`YesNoCancelDialog` has no macro escape, so the dismisser demonstrably sees one when it appears,
and it saw none for the 76 rows that reach `IJ.setupDialog`. That is the control which turns *"no
Process Stack dialog is recorded"* into *"every one of those rows took the macro arm"* — and both
halves were already committed here, unread, for four tickets.

**So the sentence at the top of this section is true and incomplete, and the difference is
per-reader.** *"Every `getNext*` reads the options string"* holds for all seven, and six of them
pass the widget's own text as the default — so an absent key yields what a click on OK yields.
`getNextBoolean` (`:1340-1354`) reads the checkbox's state and **discards** it, so **every checkbox
of every dialog in this run read false**. `docs/wayfinder/the-macro-fork.md` has the ruling and
`tools/macro_fork.py --check` the instrument: **174 of these 424 rows record one arm of two**, and
which arm is now a column rather than an assumption.

## Rows that do not return, and ij1's own switch for them

`Image ▸ Stacks ▸ Animation ▸ Start Animation [\]` never returns:
`Animator.startAnimation` spins in `while (swin.getAnimate())` on the *calling* thread
(`:112`) until something else stops it. A timeout alone therefore turns it into a
halt-and-relaunch, and it cost exactly that once.

So after — and only after — a timeout fires, the harness throws the switch ij1's own
`Stop Animation` throws: `setAnimate(false)` on every image window, plus
`running`/`running2`. The command thread then exits, the run continues, and the row records
`TIMED OUT` with a **`stopped=animation`** pseudo-field, because "did not return in 300 s
and what was still running was an animation" is more than a bare timeout says. Its slice
lands wherever the loop happened to be — 4 on one specimen, 2 on the other — which is
correctly *not* tiered, since a timed-out pass is not a measured one.

`Stop Animation` consequently records nothing: by the time it runs, its own precondition
has no animation to stop. That is a real gap in the precondition rather than a property of
the row, and it is the second entry on the list of things to revisit, after
`Properties...`.

## The interface is the wrong floor, and the check is what found it

[ADR 0014](../adr/0014-evidence-tiers.md) made `iface` a floor that can *promote* a row to
specimen-dependent but never demote one, on the grounds that the 105 `PlugInFilter` and
`ExtendedPlugInFilter` rows "write pixels by contract whatever a ticket thinks", and asked
the pane to fail if any came back invariant. **22 did**, and none of them is a wrong
reference. Implementing the interface is not what makes a filter write — `setup()`'s
returned capability flags are, and `Printer.setup` returns `DONE` for `arg=setup` (`:23`)
while `LutViewer.setup` returns `DOES_ALL+NO_UNDO+NO_CHANGES` (`:20`).

Measured, the 22 are three things:

- **8 refused for want of a specimen of the right kind.** *"8-bit binary image (0 and 255)
  required"* four times over from `EDM`, *"requires a 32-bit image"*, *"Thresholded 32-bit
  float image required"*, *"does not work with stacks"*, *"the filter cannot be the same as
  the image"*. **This is ADR 0014's `NOT RUN` outcome arriving as a refusal** — and it is
  why the reference never emits `NOT RUN` for that reason. ij1 does not decline when the
  image is the wrong kind; it errors, and an identical error on both specimens reads as
  invariant.
- **9 ran and moved nothing.** A `GenericDialog` OK'd with its own defaults writes back
  what was already there (`Set Scale...`, `Calibrate...`, `Properties...`), or the
  operation is a genuine no-op on this data — no outliers for `Remove Outliers...` to
  remove on a smooth ramp, no negatives for `Abs`.
- **5 had a real effect that is genuinely specimen-independent** — a new window
  (`Show LUT`, `Show Circular Masks...`) or the `ResultsTable` (`Summarize`,
  `Clear Results`).

So the assertion is not the interface. It is a **predicate over the observable**:

> An invariant row may not change `img.px` **without** changing `img.title`.

Pixels moving while the front image stays the same image is the thing that cannot be
specimen-independent — an 8-bit 64×64×17 stack and a 16-bit 96×64×16 one cannot agree on
what they ended up as. `img.px` *alone* is not that predicate, and this is the trap: **54
invariant rows move that digest by fronting a different image**, every `File ▸ Open Samples`
row among them.

**80 rows rewrote the same image's pixels and all 80 are specimen-dependent.** That covers
all 422 rows rather than the 105, needs no exemption list to stay green, and a new invariant
pixel-writer still fails it. The interface cross-tab stays in the pane as a *report*,
because asserting it would be asserting something false.

The nine inert rows are the price of driving 418 rows through one options string. A command
whose only effect is what its dialog says will read as a no-op when the dialog is OK'd with
its own defaults, and that is the first thing to revisit if the split ever needs sharpening.

## Two gaps published rather than left implicit

Both are the same species: a cell that *looks* like a measurement and is the absence of one.
Neither is a defect in the run — the argument for writing them down here is that a reader
comparing a transcription against this file has no other way to tell the difference.

**81 rows moved nothing this reference can see.** Their `obs` is `-` on both specimens, so
the after-side is `-` too and the tier calls them invariant on no evidence at all. A further
14 moved something on one specimen and nothing on the other, which *is* evidence. Of the 81:

| | rows | why the cell is empty |
| --- | --- | --- |
| `OK` | **65** | ran to completion and changed nothing among the 26 keys |
| `NO INSTRUMENT` | **12** | the effect is **outside the JVM** — 7 `File ▸ Show Folder` rows open an OS file browser, and 5 launch a *web* browser through `BrowserLauncher` (four under `Help`, one under `Plugins ▸ Bio-Formats`) |
| `NOT RUN` | **4** | declined before doing anything |

The 65 are two things. Most are a dialog OK'd with its own defaults writing back what was
already there — `Edit ▸ Options` alone contributes 11, and every one of the nine inert
`PlugInFilter`s above (`Set Scale...`, `Calibrate...`, `Properties...`, `Abs`,
`Remove Outliers...`) sits in this set, so that finding is a sample of this one. The rest have
a real effect that lands where there is no column: `Cache Sample Images ` writes 63.0 MiB to
disk and records `-`.

**`after=-` is therefore never a passing grade**, and a transcription of any of these 81 owes
its evidence by decomposition, as [`open-samples.md`](open-samples.md) does for the cache row.
The `<no command>` control's `-` is the one that means something, because there the emptiness
is the assertion.

## A third gap, found by transcribing a row: a tier that is the platform's

The two above are cells that record no measurement. This one is the opposite and is worse for
it — two full cells, agreeing, from **two different computations**, because something outside
the JVM rounded them to the same number.

`Image ▸ Zoom ▸ Set... ` is recorded `invariant`: `img.win=1564,137,136,114` on both
specimens. Transcribing it ([#295](https://github.com/aseeber/PyFiji/issues/295)) put a
derivation beside the cell, and the derivation is not invariant.
`Zoom.setZoom`'s area-selection branch asks the frame for
`srcWidth*mag + insets.left + insets.right + HGAP*2` at the magnification the canvas *had*,
so the small-image margins are the specimen's: **122** on the 64x64 image and **90** on the
96x64 one. Neither is 136, and no reading of ij1 produces one number for both. 136 is
`GetSystemMetrics(SM_CXMIN)` — Win32's minimum tracking width, which the peer applies to any
size a `java.awt.Frame` asks for through `WM_GETMINMAXINFO`. The row is the only one in the
reference that asks for a frame narrower than that, because it is the only one that sets a
size and does not `pack()` afterwards.

So the tier is measured, as ADR 0014 requires, and what it measured here is the desktop rather
than ij1. **Two cells agreeing is not evidence that the rule behind them is specimen-free** —
it is evidence that the *observable* is, which is a weaker statement and the one the tier
column actually makes. A machine whose `SM_CXMIN` differs would record this row as
specimen-dependent, and ij1 would be unchanged.

`ij1/image_window.MIN_FRAME_WIDTH` carries the constant with this argument attached, and
`tests/test_zoom.py` re-derives 122 and 90 rather than quoting 136 twice — which is the only
form in which this finding has an oracle. Nothing sweeps the reference for the shape; whether
any of the other 421 rows has it is unmeasured, and the way to find out is to transcribe them.

## A fourth: nine rows whose cells are a *patched* ij1's, and the split is legible

The section above found a cell measuring the desktop instead of ij1. This one finds nine
measuring **a different program**, and unlike that one it is visible in the reference without
leaving it — because the nine disagree with each other in exactly the way the patch predicts.

`ij.plugin.NewPlugin` backs all nine `New` rows. Six of them record one added non-image window
and three record none:

| the name `createMacro` is handed | rows | `wins` |
| --- | --- | --- |
| `Untitled.txt`, `Macro.ijm`, `Circle_Tool.txt` | `text`, `macro`, `macro-tool` | unchanged |
| `Script.js`, `My_Plugin.java`, `Filter_Plugin.java`, `Plugin_Frame.java`, `Prototype_Tool.java`, `Untitled` | the other six | `+<that name>` |

Read against `NewPlugin.java` alone the three are inexplicable: `:88` constructs an `Editor`
before anything can go wrong, `Editor.java:133-135` registers it from the constructor, and no
branch of `createMacro` returns early. Read against the install they are one rule —
`ij1-patcher` **replaces `createMacro`'s body**, and its arm returns above the constructor for
any name ending `.ijm`, having first rewritten `.txt` to `.ijm`. That predicate partitions the
nine exactly as the table does, and the window the three actually get is Fiji's Script Editor,
whose Swing frame `WindowManager` never sees. `docs/wayfinder/empty-cells.tsv`'s discharges for
those three rows are the measurement ([#172](https://github.com/aseeber/PyFiji/issues/172),
driven into `window-census.order.tsv`); §5 of [`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) named
the hook before any row was transcribed.

**What makes this a gap in the reference rather than a fact about Fiji** is that the `klass`
column says `ij.plugin.NewPlugin` on all nine and nothing in the asset says three of them did
not run it. A transcription checked only against the cells would have been driven to reproduce
the patcher; one checked only against ij1's source would have predicted nine windows and been
wrong about three. `ij1/new_plugin.py` and `tests/test_new_plugin.py`
([#294](https://github.com/aseeber/PyFiji/issues/294)) hold both readings at once: the name is
computed from ij1 and the *window* is decided by the patcher's predicate, so the eighteen
comparisons are against the cells and the arithmetic is against the source.

Two rows short of the whole story, and they are named rather than glossed: `Macro Tool`'s cell
is additionally a run-order artefact — `Macro` runs one row earlier and leaves the Script
Editor's tab titled the same thing — and `Text Window`'s emptiness was `unwatched subsystem`
before #172 measured the term. Neither changes the partition; both are in `empty-cells.tsv`.

**All 36 `File ▸ Open Samples` image rows were measured through a *warm* cache, so the whole
submenu says nothing about ij1's cold path.** `openURL` calls `openCachedImage` first and
returns whatever it gets (`Opener.java:445-447`), so a sample already in `<fiji>/samples` is
read from disk and the URL never resolves. Every one of the 36 records
`img.fi=<fiji>/samples/…|<url>` — the *directory* field is the cache — where a miss falls
through to the fetch and produces `img.fi=Untitled|<url>` instead.

The timings corroborate it, using a rate this file measured for itself. `Cache Sample Images `
has no existence check (`URLOpener.java:152-183`) — it re-downloads all 36 every click — so
its 5870 ms *is* 66.1 MB on the wire, 11.3 MB/s:

| row | bytes | measured | at 11.3 MB/s |
| --- | --- | --- | --- |
| `Mitosis (5D stack)` | 27.31 MB | 640 ms | 2417 ms |
| `Malaria Sporozoites (9.2MB)` | 9.66 MB | 105 ms | 858 ms |
| `Nile Bend` | 2.01 MB | **721 ms** | 178 ms |

`Nile Bend` is the tell rather than the arithmetic: it is the **slowest** of the 36 and only
the eighth largest, while the largest file is the second-slowest. Time orders by decode cost
here, not by size, which is what reading from a local disk looks like.

The cache was warm before the sweep began, not warmed by it. The 30 `open01`-`open30` rows
run at rows 10-39 of this reference and `Cache Sample Images ` at row 40, so the row that
fetches came *after* every row that read — the samples were on disk from ordinary use of the
install, which is also how
[#48](https://github.com/aseeber/PyFiji/issues/48) was able to cross-check freshly fetched
bytes against them.

**One row in this reference did take the cold path, and it is not in that submenu.**
`File ▸ Import ▸ URL...` is `URLOpener` with an **empty** argument, so it reaches the dialog
arm (`URLOpener.java:64-105`); the dismisser supplies no `url=`, so `getNextString` returns
the class's own static default, `IJ.URL2 + "/images/clown.gif"` (`:18`). `clown.gif` is **not
one of the 36** — the menu's `Clown` row is `clown.jpg`, and the only cached GIFs are
`blobs`, `boats`, `gel` and `particles` — so `openCachedImage` missed and the fetch ran. That
one cell records the other shape:

```
img.fi   Untitled|http://imagej.net/ij/images/clown.gif
```

The URL is worth a second look. `IJ.URL2` is `http://imagej.net/ij` (`IJ.java:48`), so the
static default resolves under `/ij/images/` while the `images.location` preference all 36
rows read is `http://imagej.net/images/`. Two roots on one host, and the submenu exercises
only the second.

So the cold observable is measured **once, on a different row**, and that single cell is what
a future transcription of `openURL`'s fetch branches can be held to — thin, but not nothing.
[#45](https://github.com/aseeber/PyFiji/issues/45)'s second moved premise called the cold
shape *"not in the reference"*; it is, in the one row nobody had reason to look at while the
submenu was the subject.

Consequence, and it was a decision rather than a note:
[#45](https://github.com/aseeber/PyFiji/issues/45) built the disk path because the disk path
is what the submenu measured, and a cache miss **refused by name** in
`opener.open_cached_image` rather than falling through to ij1's fetch — on the ground that
opening on the cold path would put an observable nothing had recorded behind a test that
looks like it passed.

**[#56](https://github.com/aseeber/PyFiji/issues/56) discharged that, and found the reason
had been half wrong from the start.** The cold shape *was* recorded — in this row, **line 55**
of the reference, while the sample rows the refusal was written from are **lines 11–47** — so
the missing evidence was eight lines further down the same file. (Those two numbers read
*"row 54"* and *"rows 11–40"* here until #61 checked them against the file; the same three
numbers were wrong in `CONTEXT.md`'s thirty-sixth caution, which is where the habit they
prescribe lives. Verified now.) The fall-through is real now
(`opener.open_url` carries `Opener.java:448-486`'s chain) and
[`import-url.md`](import-url.md) has what the cell settles. CONTEXT.md's **thirty-sixth**
caution is that failure mode: a refusal's reason is a claim about the evidence, and the test
that asserted its wording certified the message rather than the claim.

What has *not* changed is the narrower half: this one cell is `clown.gif`'s, so it evidences
the GIF/JPEG arm and the `img.fi` shape. **None of the 36 sample rows is evidenced on the
cold path**, and the `.tif` arm is checked a different way — against the warm cell for the
same bytes, which is `import-url.md` §7.

## Redaction: naming the root is not enough

Redaction is in the generator, per column: the working directory becomes `<tmp>`, the repo
`<repo>`, the Fiji install `<fiji>`, the user's home `<home>`. **The first sweep of the
output proved that insufficient, twice.**

- `File ▸ Import ▸ AVI...` — the Log carried a `FileNotFoundException` naming
  `OpenDialog`'s remembered directory, which is the last file this person opened.
- `File ▸ Save As ▸ Image Sequence... ` — the same directory, this time inside a
  *preference value* the command wrote.

Both read `<home>/<a user folder>/<project> <dose> <compound> - vid1...`: the root was named and
the leaf still said everything. And no punctuation terminator would have helped, because
those names hold `(`, `)`, `[` and spaces. So a `<home>` subpath is collapsed to the end of
its line, and any path still absolute after the known roots have been named becomes
`<elsewhere>`. Losing the tail of a stack trace is the right direction to fail in.

A URL is deliberately kept: `http://imagej.net/images/blobs.gif` is what `URLOpener`
fetches and is the row's whole behaviour. That is why the drive-letter pattern requires a
*single* letter not preceded by another — in `http:/` the candidate `p` is preceded by
`t` — and why the UNC pattern refuses a `//` preceded by a colon. The sweep's own first
version got this wrong and read every URL as a leak.

## One byte that made two readers disagree

Two rows are handed the `path=` option like every other row, and it points at a **TIFF**:
`File ▸ Import ▸ Results... ` and `File ▸ Import ▸ Stack From List...` read it as text and
echoed its header. `MM\0*` and the rest arrived in a `ResultsTable` heading and a Log
line — including a **vertical tab**, which `[\t\r\n]` does not catch and which Python's
`str.splitlines()` *does* treat as a line break.

Eight of them turned 168 rows into 176 for one reader and not for the file, and every line
still had 17 columns. `tsv()` now strips every C0 control at the source, and `read_tsv`
splits on `\r?\n` alone — two independent guarantees, because a reference is read by more
tools than the one that wrote it.

## The sweep had to be stopped from quitting the application it was measuring

Three launches ended mid-sweep with no exception, no final log line and no env table —
at rows 167, 130 and (in a different run) 167 again, so not any one row. Each time
`~/.imagej/IJ_Prefs.txt` had moved: **deleted** while `Edit ▸ Options ▸ Reset... ` was
still in the sweep, and afterwards merely **rewritten**, 48 bytes shorter with a fresh
timestamp.

Only one thing does that. `Prefs.savePreferences()` (`Prefs.java:527-534`) has two callers,
and the reachable one is `ImageJ.quit()` (`:864`), whose reachable caller is
`ImageJ.windowClosing` (`:665-669`) — a listener ij1 registers on itself at
`ImageJ.java:191`. So something was closing the ImageJ main window.

**The listener is now removed, and one of ours logs the attempt in its place.** Not as a
diagnostic convenience: a sweep that can quit the application it is measuring has failed
whatever else it recorded, and quitting rewrites the file every measurement in this repo
is verified against. `Runtime.getRuntime().halt(0)` was never protection against this — it
governs the exit this script takes, and this was a different exit.

**The guard has not yet had to fire.** The root cause turned out to be the unbounded EDT
drain below: once that was bounded the launches stopped dying, and the final run logged zero
close attempts. So the honest account is that the guard is a standing protection whose need
has not recurred — not that it prevented the two rewrites, which the drain fix also
explains. It stays because the failure it blocks is one this reference must not be capable
of.

The general lesson is the one this whole ticket keeps arriving at. Backing the preferences
up before a launch and comparing after it is what turned three silent, unexplained deaths
into something with a mechanism to look for. Nothing else in the run would have noticed.

## How the run went

Resumability is not a convenience here. A launch reads back the rows already in the TSV
and skips them, so a watchdog halt, a per-command timeout or an unexplained JVM death
costs **one row rather than the run** — and the same mechanism, used deliberately, is how
a generator fix gets applied to rows already gathered: delete them and relaunch.

It was needed **eight times**, and the reference is complete because of it. Two rows do not
return by design and cost a 5-minute timeout each. Three launches ended abruptly at rows
167, 130 and 130, and none of them was the row's fault — that was the unbounded
`invokeAndWait` in the reset, which is not covered by the per-command timeout, so a busy
EDT stalled the run with nothing to end it. Once the drain was bounded, the sweep ran 292
rows in one launch and finished. Four generator fixes were applied to rows already gathered
by deleting those rows and relaunching, which is the resume used deliberately rather than
in recovery.

The final launch: `EDT drains that timed out: 0`, no quit attempted, `IJ_Prefs.txt`
byte-identical.

`IJ_Prefs.txt` was backed up before every launch and compared after every one. It survived
all of them byte-for-byte except the one described above, and that is how the
`Reset... ` finding was made rather than missed.

## What the resume cost, and it is in the paragraph above (#189)

*"Three launches ended abruptly at rows 167, 130 and 130 ... the sweep ran 292 rows in one launch
and finished."* That sentence was written as a note about recovery. It is also the record of a
**precondition change**, and [#189](https://github.com/aseeber/PyFiji/issues/189) found the cell it
cost.

The last launch of that run began at table row **133** — the env table's *rows already recorded
before this launch* reads 132, the two controls plus 130 labels — so it never ran
`Edit ▸ Options ▸ Conversions...` at row 130. That row writes `ImageConverter.doScaling`, a
`private static` initialised `true` that nothing persists and nothing resets, and the harness's arm
unticks its *Scale when converting* box. So `Image ▸ Type ▸ 8-bit` at row 145 was measured with the
flag at its **startup** value in that run and at **false** in the re-take, and its cell for the
16-bit specimen moved from `e7290977` to `1bffa7ef` with the input digest and the display range
byte-identical on both sides. The second of those is the digest of 98 304 bytes of `0xFF` — the
specimen turned blank white.

Two things to take from it, for anyone reading a cell of this table or taking the next one.

**A resumable sweep owes its resume points to its own env table**, beside the row counts. `done[]`
makes each row's JVM age unknowable from the output alone, and a static written before a break is
absent after it. Both halves of the current reference record `0` there, which is the only reason
their cells are one JVM's.

**And the boundary is a free natural experiment, so read it before overwriting it.** 292 rows were
measured under two values of every static written before the break; ten pixel cells moved between
the two references; nine are already named by `tools/cell_reproducibility.py`'s census of cells that
do not reproduce. Residue: one. That subtraction is how the exposure of this whole class of
contamination became a measurement instead of an estimate — `tools/static_writers.py` is the census,
`docs/wayfinder/static-writers.tsv` the table, and ADR 0014's #189 section the ruling.
