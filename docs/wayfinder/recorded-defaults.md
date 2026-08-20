# What a row's dialogs default to, measured — and what the control found instead

[#155](https://github.com/aseeber/PyFiji/issues/155). [#144](https://github.com/aseeber/PyFiji/issues/144)
ruled that every cell in `docs/wayfinder/command-effects.tsv` is evidence about **one arm of a
fork**, and owed a re-measurement of the other arm on a named row list. This is that
re-measurement: 92 rows, two launches, and it has two results rather than one.

**The one the ticket asked for:** 12 rows' committed cells describe a behaviour a click does not
produce, 31 are settled in the reference's favour, and 48 the instrument cannot reach — with the
reason named per row (§2, §3).

**The one it did not:** rows carry a cell that depends on **run history** the precondition does
not reset, and some of those are tiered `specimen-dependent` because of it. That came out of the
control refusing the first shape of the instrument, and it is the more consequential of the two,
because a tier is what ADR 0014 uses to decide what evidence a row owes (§4).

> **The counts this section used to give (10 rows, four of them tiered) are deleted rather than
> corrected, by [#163](https://github.com/aseeber/PyFiji/issues/163).** They were right about this
> instrument's 92-row scope and wrong about the reference, and the population is now the output of
> something: run `python tools/run_order_tiers.py`, which screens all 424 rows offline, or read it
> off `command_survey.py --pane tier`. #163 also ruled the four's *cause* — it is one missing branch
> in the harness rather than a limit on what a precondition can know — and attributed
> `Image Calculator...`. See §4's correction block.

The instruments are `tools/command_effects.js`'s second entry (the re-drive, taken when
`build/rd155/redrive.txt` is present) and `tools/recorded_defaults.py` (the plan, the ruling and
the offline re-derivation). The tables are `docs/wayfinder/recorded-defaults.tsv` and
`docs/wayfinder/recorded-macros.tsv`.

## 1. The instrument, and why it is one command per row

With a `Recorder` open and `recordInMacros` set, `GenericDialog.getNextBoolean` records the
checkbox's **current** state before throwing it away for the macro answer:

```java
Checkbox cb = (Checkbox)(checkbox.elementAt(cbIndex));
if (recorderOn) recordCheckboxOption(cb);          // cb.getState(): the click's answer
boolean state = cb.getState();
if (macro) state = isMatch(macroOptions, key+" ");  // false unless the key is PRESENT
```

`GenericDialog.java:1343-1345`, and `getNextBoolean` is the odd one out among the four readers:
`getNextNumber` overrides at `:1195-1198` and records at `:1230-1232`, `getNextString` at
`:1315-1324`/`:1325-1333`, `getNextChoice` at `:1389-1394`/`:1395-1396`. Only the checkbox reader
records first.

**What it records is the widget's `addCheckbox` default, and that is not the same sentence as "what
a click would have found".** An earlier draft of this document said the second and it was wrong.
On the macro arm the dialog is disposed **unshown** — `setVisible(true)` is on the `!macro` arm only
(`:1568`) — so no click ever occurs and nothing syncs a `Checkbox` from the options string.
`recordCheckboxOption` reads `cb.getState()` (`:1261-1269`), which is still whatever `addCheckbox`
stamped on it (`:562`, `cb.setState(defaultValue)`).

So the instrument measures **the default the plugin passed to `addCheckbox`**, and that equals a
click's answer exactly when the plugin seeds the widget the same way on both arms. Nearly every row
does; §3.3 is the one that does not, and it is a limit rather than a coincidence. Measured, per row,
rather than read off the 226 `Prefs.*` and field expressions a source scan cannot evaluate.

**Three things it takes to get the answer out, all three found by reading rather than by running.**

* **`recordInMacros` is the gate, not `record`.** `showDialog()` under macro options sets
  `recorderOn = Recorder.record && Recorder.recordInMacros` (`:1511`), and the `Recorder`
  constructor sets `recordInMacros = false` (`Recorder.java:59`). Both statics must be true or
  every `getNext*` records nothing and the pass is silently empty.
* **A real instance is required even though `recordOption` never checks for one.**
  `Recorder.recordOption` appends to a static with no `recordingEnabled()` test (`:472-482,
  :521-534`), so the options accumulate without a window — but `Executer.run:64-70` wraps every
  command in `setCommand`/`saveCommand`, and `saveCommand` ends with `commandName = null;
  commandOptions = null;` **outside** its own guard (`:685-686`, guard opened at `:563`). So when
  `saveCommand` is *reached* those two statements run, guard body or no, and by the time `IJ.run`
  returns the static is already cleared: the textArea is the only surviving copy. That is why #155
  is a launch — `Recorder` is a `PlugInFrame`.

  Two gates on that sentence, both of which this instrument arranges rather than inherits. Nothing
  reaches the textArea at all unless `Recorder.recordInMacros` is true: on a `Run$_` thread
  `setCommand` returns at `:152-157` and leaves `commandName` null, so `saveCommand`'s guard fails
  and every `textArea.append` is skipped while `:685-686` still run. That flag is false in every
  UI-reachable state (`:59`; `Interpreter.java:191`; set true only at `ThresholdAdjuster.java:849`
  and `MacroInstaller.java:457`), which is why `recordPass` sets it by hand. And on the **throw**
  path `saveCommand` is not reached at all — `Executer.run`'s `catch` at `:74` swallows the
  Throwable — so the statics stay set; harmless here only because the next pass's `setCommand`
  nulls `commandOptions` before anything reads it.
* **The drive string is `OPTIONS` plus what the Recorder added**, not the recorded string alone.
  Driving `rec` by itself would move two variables — it would also drop the `path=` stand-in the
  reference gives every row for the file a user would have chosen — and a cell that differed then
  would not say which change moved it.

## 2. The result

**92 rows, two launches, and the answer per row.**

| verdict | rows | what it means |
| --- | --- | --- |
| `covers the click arm` | **28** | the Recorder added arguments and the observable did not move |
| `diverges` | **12** | it added arguments and the observable moved — the committed cell describes a behaviour a click does not produce |
| `no fork after all` | 3 | the dialog was read and every box defaulted clear, so the click's options *are* the harness's |
| `the Recorder is silent` | **44** | nothing was recorded; the fork stays open, and §3.2 is why for most of them |
| `recorded another shape` | 4 | recorded as `open(…)`, `saveAs(…)` or a commented-out `//run(…)`, which this cannot feed back |
| `not measured` | 1 | `Animation Options...`, whose click arguments carry `start` |

So of the 92, **31 are settled in the reference's favour** and **12 are settled against it**; 48 the instrument cannot answer, and it says so per row rather than defaulting them to either side.

**The twelve, each attributed to the key that moved it.** A divergence is only evidence if it can be pinned to what was added, so the added tokens are printed beside every one:

| row | class | the click adds |
| --- | --- | --- |
| `Canvas Size...` | `CanvasResizer` | `width=64 height=64 position=Center zero` |
| `Scale...` | `Scaler` | `x=0.5 y=0.5 z=1.0 width=8 height=8 depth=17 interpolation=None average process create` |
| `Apply LUT` | `LutApplier` | `black` |
| `Make Binary` | `Thresholder` | `black` |
| `Convert to Mask` | `Thresholder` | `black` |
| `Bandpass Filter...` | `FFTFilter` | `filter_large=40 filter_small=3 suppress=None tolerance=5 autoscale saturate` |
| `FD Math...` | `FFTMath` | `image1=second operation=Correlate image2=second result=Result do` |
| `Analyze Particles...` | `ParticleAnalyzer` | `display clear overlay add` |
| `Distribution...` | `Distribution` | `parameter=X automatic or=10 and=0-0` |
| `Histogram` | `Histogram` | `bins=256 use x_min=0 x_max=255 y_max=Auto` |
| `Surface Plot...` | `SurfacePlotter` | `polygon=100 shade draw_axis smooth` |
| `Gel Analyzer Options...` | `GelAnalyzer` | `vertical=1 horizontal=1 label invert` |

`Make Binary`, `Convert to Mask` and `Apply LUT` are one finding in three rows and they are
[#154](https://github.com/aseeber/PyFiji/issues/154)'s residue measured. The click supplies `black`,
so `Prefs.blackBackground` is true for the length of the conversion and `Thresholder:246`'s
`(invertedLut && Prefs.blackBackground) || (!invertedLut && !Prefs.blackBackground)` is false on both
disjuncts — `ip.invertLut()` is never called, and the committed cell's `img.lut=256:6791bece` term has
no counterpart in the click arm. **The reference records a LUT inversion a click does not perform on
this install.**

`Scale...` is the largest: the click adds `create`, so it makes a *new* image where the reference
scaled in place — a different window, a different title and a different pixel digest.

**The control: 51 rows driven with the reference's own options string, 43 reproducing its cell exactly.**
The 8 that miss are named in `recorded_defaults.CONTROL_MISSES` with what differs, and
`--check` fails on a ninth. **None of the twelve divergences is among them**, which is the scoping
sentence that lets the twelve be read at all: a row whose harness fidelity is in question cannot also
be evidence about a click.

**The seven's Yes arm, which the reference does not hold.** Driving `stack` gives the
`flags|DOES_STACKS` cell for all seven; five differ from the No arm and two do not:

| row | Yes against No |
| --- | --- |
| `Remove Outliers...` | **differs** |
| `Options...` | same |
| `Reciprocal` | **differs** |
| `Abs` | **differs** |
| `Show Circular Masks...` | same |
| `Image Calculator...` | **differs** |
| `Analyze Particles...` | **differs** |

`Options...` and `Show Circular Masks...` land on the same cell either way, which is worth as much as
the five that move: for those two the `DOES_STACKS` question #144 raised turns out not to matter.

## 3. The three places the Recorder cannot see, each with its citation

The ticket's premise was that this instrument answers the whole fork. It does not, and the three
holes are worth more than the rows they cost, because each is a general fact about ij1's recording
order rather than a property of a row.

### 3.1 `IJ.setupDialog` records below its own early return

#155 and `the-macro-fork.md` §9 both say `setupDialog` records `stack` for a Yes and `slice` for a
No (`IJ.java:1287,1291`), so the recorded string would settle *Process Stack?* too. **Both sites
sit below the `macroOptions!=null` early return** (`:1263-1268`). Under the only door the reference
has, `setupDialog` returns before either can run.

Nothing could have answered it, either, and that is the sharper half: *Process Stack?* is a
`YesNoCancelDialog`, which has **no default to accept** — three buttons, and the user picks one.
What it does have is a *focused* button, and it is **Yes**: `yesB.requestFocusInWindow()` at
construction (`YesNoCancelDialog.java:63`), `yesB.requestFocus()` again on first paint (`:124`),
and `keyPressed`'s `VK_ENTER` falls through to `yesPressed` unless Cancel or No holds focus
(`:91-101`). So the arm the reference does **not** hold is the one a keyboard dismissal reaches,
and the cell it does hold is the one a user reaches by choosing No on purpose.

Hence the third pass: the seven rows of `the-macro-fork.md` §6 are also driven with `stack`
appended, which is the Yes answer by ij1's own construction, and the cell lands in
`stack_after_*`. That is a measurement the Recorder did not give and a reading could not.

### 3.2 A filter that reads its dialog through `dialogItemChanged` records nothing

`showDialog()` under macro options calls `dispose()` **before** it assigns `recorderOn`:

```java
if (macro) {
    dispose();                                              // :1509
    recorderOn = Recorder.record && Recorder.recordInMacros; // :1511
}
```

and `dispose()` calls `finalizeRecording()` (`:1943-1951`), which is where the dialog listener is
invoked (`:1580`) — with `recorderOn` still false, and `:1586` then sets it false again. Under a
click the order reverses (`dispose()` sets `recorderOn = Recorder.record` on its `!macro` arm) and
the listener pass *does* record.

**But "a filter that reads through `dialogItemChanged` records nothing" is too broad, and the
measurement says so.** It splits on whether the plugin re-invokes its own listener **after**
`showDialog()` returns:

| | rows | measured `rec_a` |
| --- | --- | --- |
| reads only in the `finalizeRecording` pass | `Remove Outliers...`, `Median...`, `Gaussian Blur...`, `Grid...` | *nothing recorded* |
| re-invokes its listener after `showDialog` | `Find Maxima...` (`MaximumFinder:147,151`) | `prominence=10 output=[Point Selection]` |
| | `Options...` (`Binary:71,77`) | `iterations=1 count=1 black` |

`MaximumFinder.showDialog` calls `gd.showDialog()` at `:147` and then
`if (!dialogItemChanged(gd, null))` at `:151`; `Binary` does the same at `:71`/`:77`. On the macro
arm that second pass runs with `recorderOn` **true** from `:1511` and the counters already reset
(`:1588`, `:1949`), so it records. On the click arm the `finalizeRecording` pass has already
recorded and `:1586` has cleared `recorderOn`, so the second pass is silent — each path records
exactly once, by two different routes.

So the hole is real and it is **narrower than the family**: it is a listener-only plugin that does
*not* re-read. An earlier draft of this document stated the broad version, and it would have
predicted `Find Maxima...` records nothing. It records.

### 3.3 A row can clear its own default before the widget is built

`Thresholder.convertStack` has two arms and they seed the same widget differently.
`:57`'s `if (!IJ.isMacro())` takes `useLocal = staticUseLocal` (`:60`, and the static is declared
`true` at `:32`); the `else` arm forces `useLocal = false` (`:69`). **Only then** is the widget built
— `gd.addCheckbox("Calculate threshold for each image", useLocal)` at `:76` — and
`addCheckbox` stamps that value onto it (`GenericDialog.java:562`).

Under the harness `IJ.isMacro()` is true, so the widget is created **false**, and §1's rule then
applies exactly: the instrument records the `addCheckbox` default, which here is a constant the
plugin injected rather than anything a user would see. This is the one row where "the widget's
default" and "what a click would have found" come apart, which is why §1 states the first and not
the second.

**And the sharper fact, which an earlier draft of this document missed:** the instrument would
report `false` for this box *even if the options string said `calculate`*. `recordCheckboxOption`
reads `cb.getState()` before the override, so the recorded value is `:69`'s constant while the
plugin's *behaviour* at `:98` honours the option. Worse, silently: `:91-96` have already recorded
`method=` and `background=`, so `commandOptions` is non-null and `recordCheckboxOption`'s
`else if (Recorder.getCommandOptions()==null)` placeholder (`:1266`) is skipped — the key is dropped
with no trace.

[#154](https://github.com/aseeber/PyFiji/issues/154) named this fork as the sharpest one in #144's
population, and it stays unmeasured: the arm that shows the ticked box is the arm this harness never
takes. (Scope: single-plane images never reach this dialog at all — `run()` dispatches to
`applyThreshold` when `getStackSize()==1` and calls `convertStack` only for stacks, `:44-49`. Both
specimens are stacks.)

## 4. The reference's two passes are not interchangeable, and its own control said so

**This is the finding the ticket did not go looking for, and it is about `command-effects.tsv`
rather than about the fork.**

The first shape of this instrument was one loop: record a row's click arguments, then immediately
drive them. It ran 33 rows and **its own control refused it.** Four rows whose drive string was the
reference's own options string did not reproduce the reference's cell, and all four came back with an
*empty* observable where the reference had a real one:

| row | reference's `after_a` | the re-drive's |
| --- | --- | --- |
| `Point Tool...` | `prefs=(+.point.size=1,+.point.type=0)` | `-` |
| `Brightness/Contrast...` | `wins=Results\|B&C; undo=0; img.thr=none` | `-` |
| `Window/Level...` | `wins=Results\|W&L; undo=0; img.thr=none; dlg=ContrastAdjuster[W&L]` | `-` |
| `Color Balance...` | `wins=Results\|Color; undo=0; img.thr=none; dlg=ContrastAdjuster[Color]` | `-` |

The cause is the *count of invocations*, not the row. `reset()` restores the preferences map, the
window cascade, the toolbar and the specimen — but a row's **first invocation in a JVM** can do
things a later one cannot: create a preference key that was absent, open a singleton window that is
then already open, populate a static cache. A drive pass that follows two record passes of the same
row is that row's **third** invocation, and the committed cell it is diffed against is a **first**.

**And the reference carries the same asymmetry inside itself.** Its pass a is a row's first
invocation and its pass b is the second, so for a row whose observable includes a first-time-only
effect the two passes differ *for that reason*:

| row | reference `after_a` | reference `after_b` |
| --- | --- | --- |
| `Point Tool...` | `prefs=(+.point.size=1,+.point.type=0)` | `prefs=-` |
| `Brightness/Contrast...` | `wins=Results\|B&C; undo=0; img.thr=none` | `wins=Results; undo=1; img.thr=61259-62009` |

Those rows are then tiered **`specimen-dependent` on an artefact of run order**, not on the
specimens — and a tier is what ADR 0014 uses to decide whether a row owes a purpose-built reference.

**So the shape changed: two phases, in two JVMs.** Phase `record` writes strings and takes no
snapshots; phase `drive` runs in a fresh JVM, where each drive pass is its row's first invocation —
which is what the reference's own pass a is. The strings cross the gap through a working file under
a gitignored directory, carrying the raw options with the redacted ones beside them.

**And the four rows get a control that isolates the cause.** Every other pass in this table varies
the specimen between passes, so a difference has two candidate causes. `AGAIN` drives specimen a a
*second* time with the same string, varying only whether the row has run before:

| row | first invocation | same specimen, again |
| --- | --- | --- |
| `Point Tool...` | `prefs=(+.point.size=1,+.point.type=0)` | `prefs=-` |
| `Brightness/Contrast...` | `wins=Results|B&C; undo=0; img.thr=none; dlg=ContrastAdjuster[B&C]` | `wins=Results; undo=1; img.thr=51-199; dlg=-` |
| `Window/Level...` | `wins=Results|W&L; undo=0; img.thr=none; dlg=ContrastAdjuster[W&L]` | `wins=Results; undo=1; img.thr=51-199; dlg=-` |
| `Color Balance...` | `wins=Results|Color; undo=0; img.thr=none` | `wins=Results; undo=1; img.thr=51-199` |

**All four move.** And the shape they move to is the reference's own `after_b`: for
`Brightness/Contrast...` the reference records `wins=Results; undo=1; img.thr=61259-62009` on pass b,
which is this table's `again` cell with the 16-bit specimen's threshold numbers. So the reference's
pass-a/pass-b difference for these rows is **invocation order**, measured, and their
`specimen-dependent` tier is a reading of the harness rather than of the specimens.

Taken with the eight control misses (`CONTROL_MISSES`), a set of distinct rows of
`command-effects.tsv` carry a cell that depends on run history the precondition does not reset. **The
size of that set is `tools/run_order_tiers.py`'s output and is not retyped here (#163).**

### The correction, from #163: the four were this instrument's scope, and the cause is one branch

Everything above is right about the rows it drove and wrong about the population, and both halves
matter.

**The number was four because the re-drive's plan was 92 rows of 424.** Screening the committed
reference offline — no launch — finds more, and the five it adds (`Threshold...`,
`Channels Tool...`, `Color Picker...`, `New Hyperstack...`, `Measure...`, plus `Make Composite`
whose tier stands over a contaminated cell) all sit outside those 92. `tools/run_order_tiers.py` is
the screen and its `KNOWN` census is the population; the predicate is that a differing term names a
window, a preference key or a dialog, is on the **first-invocation** side, and nothing else the two
passes disagree about was moved by a pass that moved anything at all.

**`New Hyperstack...` is the measured confirmation, and it was already committed.** Its tier is
`specimen-dependent` in `command-effects.tsv` and `invariant` in `recorded-defaults.tsv` — the same
row, two launches, two tiers, and the specimens never changed. This document recorded its `wins=`
term as a control miss and never noticed the tier had moved with it.

**And the `again` control proves the cause but cannot supply the tier.** The two axes are the
specimen and the invocation count; `after_a` is (a, first), `after_b` is (b, second) and
`again_after` is (a, second). The cell the tier needs is **(b, first)**, and no launch has taken it.
So "their `specimen-dependent` tier is a reading of the harness" is right, and the corrected tier is
*unmeasured* rather than known to be `invariant`.

**The cause is one missing branch, not a limit on the precondition.** `closeEverything` tests
`w instanceof PlugInFrame` (`command_effects.js:1311`), and `ContrastAdjuster`, `ThresholdAdjuster`,
`Channels` and `ColorPicker` all extend **`PlugInDialog extends java.awt.Dialog`**
(`ij/plugin/frame/PlugInDialog.java:9`) — so they take the `else` branch and are `dispose()`d without
ij1's own `close()`, which is the only writer of `instance = null`
(`ContrastAdjuster.java:1160-1162`). The next invocation then takes `instance.toFront(); return;`
(`:83-84`) and moves nothing. §7's claim that re-tiering "needs the precondition to reset a plugin's
own statics" is therefore wrong in the half that matters: calling the class's own `close()` clears
the static, so nothing has to know which statics exist. `Point Tool...` is the exception and it is
the *other* mechanism — ij1's static caches of preference values, which no bounded reset reaches.

## 5. What the smoke launch found before the sweep, and what it changed

Four rows, chosen rather than sliced (`recorded_defaults.SMOKE`), and each of the four moved
something.

* **`Make Binary` diverges, and it is #154's residue measured.** The click supplies `black`, so
  `Prefs.blackBackground` is true for the length of the conversion, and `Thresholder:246`'s
  `(invertedLut && Prefs.blackBackground) || (!invertedLut && !Prefs.blackBackground)` is false on
  both disjuncts — **`ip.invertLut()` is not called at all**. The committed cell's
  `img.lut=256:6791bece` term therefore has no counterpart in the click arm: the reference records
  a LUT inversion a click does not perform on this install.
* **`Conversions...` recorded different strings on the two passes**, which cannot be the specimens
  disagreeing: a checkbox default comes from a static, not from the image. It is the row writing
  its own macro answer back into the static its default came from — `scale` on pass a, a bare space
  on pass b. `recorded_defaults.wrote_back_its_own_default` is the detector, and the reason it is a
  detector rather than a fix is in that function's docstring: the fix would change `reset()`, and
  `reset()` is what produced the cells being compared against.
* **`Text Window` recorded no options at all**, falsifying this ticket's own written prediction —
  see §5.
* **`Remove Outliers...` recorded no options either**, which is §3.2, found rather than reasoned.

Two changes to the instrument came out of it. `differs` now separates `nothing recorded` (`""`)
from `neither` (`" "`), because a dialog read with every box clear is an *answer* and a dialog
nobody asked is the absence of one. And macro lines are redacted **inside their string literals
only**: `path()` collapses a still-absolute path to the end of its line, which is right for a Log
line and wrong for a macro line — the first smoke launch turned `//setThreshold(51, 199);` into a
bare `<elsewhere>`, because `//s` matches the UNC pattern. Confining the collapse to the literal
loses nothing a reader is entitled to and makes the parse committed and the parse driven agree by
construction.

## 6. A prediction, written before the launch and wrong

The offline prediction was that **nine** rows would record a ticked checkbox, all of them at
`NewPlugin:158`'s `addCheckbox("Menu Bar", true)` — the only literal `true` among the eight in the
tree that any reference row reaches. The measured answer is **one**, and the two wrong numbers on the
way to it are worth more than the right one.

`NewPlugin.run` calls `showDialog()` **only** under `if (arg.equals("text+dialog") || type==TABLE)`
(`:66-67`), so the first correction was seven of the nine — and the smoke's first row said so:
`Text Window` recorded `run("Text Window");`, no options at all.

**That correction was still wrong, because there is a second and opposite guard.** Inside
`showDialog`, `:158` sits in `if (type!=TABLE) {` (`:156-161`), and the readback matches it —
`menuBar = gd.getNextBoolean()` at `:171` is inside `if (type!=TABLE)` at `:170`, while the TABLE
branch (`:177-181`) reads only the width and height. So `type==TABLE` **enters** `showDialog` and
**skips the checkbox**: TABLE is exactly the set the checkbox excludes. Eight of the nine cannot
reach `:158`, not seven, and the one that can is `text+dialog` alone.

Measured, and this is what settles it:

| row | arg | measured `rec_a` |
| --- | --- | --- |
| `Text Window...` | `text+dialog` | `name=Untitled width=80 height=24 menu` |
| `Table... ` | `table` | *nothing recorded* |
| `Text Window` | `text` | *nothing recorded* |

`menu` is the ticked box; `Table... ` reaches the dialog and records nothing. (`Table... ` is not one
of the nine `IJ_Props.txt` rows either — its argument is synthesised at `Executer.java:173-174` — and
it can reach `:158` only by *ceasing* to be TABLE, which `:56-59` does when a macro's options carry
`[Text File]`.)

The cause is in `tools/macro_fork.py`, and it is #144's own complaint one indirection deeper.
`_ENTRY_METHODS` was `{"run", "setup", "showDialog"}`, matched by method **name**: a site in one of
those is `structural`, meaning reached by every row the class backs. That is correct for an
`ExtendedPlugInFilter`, whose `showDialog` `PlugInFilterRunner:61-63` calls unconditionally. It is
wrong for a plain `PlugIn` whose `showDialog` is a private helper called under an `arg` guard —
and `arg_reach` even *finds* the guard (`equals:text+dialog -> showDialog`) before the structural
closure overrides it in `_basis`.

**24 rows in 5 classes** are attributed a `showDialog` site their own argument may not reach:
`NewPlugin` 9, `GelAnalyzer` 7, `FFT` 5, `Compiler` 2, `Concatenator` 1. Not fixed here, on
purpose — the fix moves `macro-fork.tsv`'s basis column and so the scope query this ticket ran,
and a scope that changes mid-ticket is not a scope. Filed separately, with this table as its
evidence.

**Fixed by [#164](https://github.com/aseeber/PyFiji/issues/164), and the table above is what
licensed it.** The framework calls a *signature*, not a name, so `showDialog` earns entry only at
`showDialog(ImagePlus, String, PlugInFilterRunner)` — `the-macro-fork.md` §12 has the ruling and the
row-by-row movement. Two things in the paragraphs above were wrong and are worth keeping visible.
The population, re-derived from the query rather than copied, is **25 rows in 6 classes**, not 24 in
5: `ij.plugin.MacroInstaller` is the row this list dropped. And the same collision holds for
**`setup`** — 6 classes over 13 rows, `ij.plugin.Clipboard` among them — which a per-class
`ExtendedPlugInFilter` test would have left alone; `ij.plugin.frame.ThresholdAdjuster` is the row
that moved on it, and it is not in either list.

**Fourteen of these rows left `scope()` (91 to 77, nothing joined), and every one of them reads
`nothing recorded` in the table above.** That column is #155's own measurement, taken before the
reading was corrected, and `recorded_defaults.SCOPE_UNFORKED` now holds every departure to both — so
a reading and a launch cannot disagree here quietly again. That the answer sat in this file for two
tickets is `CONTEXT.md`'s hundred-and-tenth caution.

## 7. What is owed after this

* ~~**Four rows are tiered `specimen-dependent` on run order.**~~ **Filed and answered by
  [#163](https://github.com/aseeber/PyFiji/issues/163)**, which found more of them than four, ruled
  the cause to be one missing branch rather than a limit on the precondition, and left the re-take
  itself to [#185](https://github.com/aseeber/PyFiji/issues/185). The half of this bullet that
  survives is the last sentence: `reset()` is what produced every committed cell, so it cannot
  change without re-running the 424, and that is the whole cost of the repair. See §4's correction.
* ~~**`Image Calculator...`'s control miss is unattributed.**~~ **Attributed by #163, and the
  interesting half is that this bullet's own premise was wrong.** The reference recorded no
  calculation: `5341e6b2` is the *untouched* digest of the 16×16 `second` window — `Close` and
  `Put Behind [tab]` front it without touching a pixel and report the same value — and this row's
  cell agrees with `Put Behind [tab]`'s on all 17 shared fields on both passes while Put Behind
  carries one field *more*. The whole committed observable is one call,
  `WindowManager.setCurrentWindow` at `ImageCalculator.java:249-251`, reached only when
  `createWindow` is false; both operands default to `second`, which is all-zero, so `Add` is a no-op.
  So the re-drive's `obs_a` of `-` means the front did not change, not that a calculation failed.
  Four of the five decision variables (`title1`, `title2`, `operator`, `createWindow`, `:23-27`) are
  private statics rewritten on every run, so the row is run-history-dependent by a named mechanism —
  and the *pass* that flipped stays unpinned, because those statics are private and no column holds
  them. What would pin it is exactly `docs/agents/measuring.md`'s existing rule arriving from the
  other side: a row whose plugin keeps its decision in a static needs that static as a column, per
  pass. Its `stack_after_*` cell is still reported rather than relied on.
* **44 rows the Recorder cannot answer.** §3.2 explains most of them and §3.1 the seven, so the
  residue is small and named — but it is 44 rows whose other arm is still unmeasured, and the
  instrument that would reach them is a click, not a macro.
* ~~**`macro_fork`'s `_ENTRY_METHODS` treats `showDialog` as an entry point by name.**~~
  **Answered by [#164](https://github.com/aseeber/PyFiji/issues/164)**, which made the test the
  interface's *signature* rather than the name, found the same collision on `setup` (6 classes, 13
  rows), and re-derived the population as 25 rows in 6 classes rather than the 24 in 5 this file
  named. 23 rows moved and none gained a claim; six of them left `one arm of two` for
  `no fork site`, which is stronger evidence and not weaker. `the-macro-fork.md` §12; §6 above is
  still the worked case, and it is also the evidence that licensed the fix.

## 8. Verification

```
python tools/recorded_defaults.py --check
python tools/macro_fork.py --check
python -m pytest tests/test_recorded_defaults.py
```

52 tests at three tiers, and **a mutation pass of 34 mutants with 34 killed**. Six of the 34 survived
the first pass and every one was the same class: *a `--check` guard the committed data never trips
cannot be killed by that data.* Each now has a planted case, driven through monkeypatched readers so
that what is tested is `check`'s decision and not its IO. Two of those planted cases then had to be
**isolated** — they asserted exit 1, which a second guard also produced, so the mutant survived while
the test passed. A test that asserts an exit code has to be the only reason for it.

`IJ_Prefs.txt` byte-identical across every launch, md5 `6b4b5abc…`, backup `build/IJ_Prefs.155.bak`
— the same digest #144 recorded, so the install's preferences are the ones both readings rest on.

**The control is what makes the rest readable.** A row whose recorded options add nothing is driven
with the reference's own string, so its drive pass re-measures the committed cell; if those rows
reproduce, the second entry in `command_effects.js` still produces the reference, and if they do
not, no `diverges` verdict in the table means anything. `recorded_defaults.reproduces` is that
column and `--check` fails on a single miss.
