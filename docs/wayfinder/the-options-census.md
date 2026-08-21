# The options census: seven rows, ten terms, and a digest that reaches one of them

[#174](https://github.com/aseeber/PyFiji/issues/174) asked whether one
`Prefs.saveOptions(new Properties())` digest covers `Edit ▸ Options ▸ Conversions...`, `Misc...`
and `DICOM...`, and what the witness is for four other rows that write a static nothing watches.

**The digest is not coarse; it does not reach.** In the reference's own arm it moves for **one** of
the seven rows. The answer that does work is ten terms over nine owners, of which six are not
`ij.Prefs` at all — and the expensive half of it is not the read but the **restore**, because every
term any of the seven rows moves survives `reset()` and would publish 1,034 cells that are the
walk's history rather than any row's.

The instrument is `tools/options_census.js`, the reader is `tools/options_census.py --check`, and
the eight committed tables are `docs/wayfinder/options-census.{pristine,armed}.{a,b}.tsv` and
their `-env` siblings. Four launches: two arms crossed with two specimens, one specimen per launch
because [#185](https://github.com/aseeber/PyFiji/issues/185)'s rule is that a comparison varying
two things is partly a reading of the wrong one.

```
python tools/fiji_locks.py --launch tools/options_census.js --env PYFIJI_OC_ARM=pristine --env PYFIJI_OC_SPECIMEN=a
(...pristine/b, armed/a, armed/b)
python tools/options_census.py --check
```

## 1. What was asked and what came back

Seven rows, all tiered `invariant`, all `outcome=OK`, all `obs_a = obs_b = -`. Every cell of every
column agrees between specimen a and specimen b in both arms except `spec` and `ms`, so the
tier is measured here rather than inherited.

| row | label | `pristine` moves | `armed` moves | the digest sees it |
| --- | --- | --- | --- | --- |
| 86 | `File ▸ Page Setup...` | `printer` | `printer` | never |
| 129 | `Edit ▸ Options ▸ Conversions...` | `conv` | `opts`, `prefsx`, `conv` | armed only |
| 130 | `Edit ▸ Options ▸ DICOM...` | — | `opts`, `prefsx` | armed only |
| 134 | `Edit ▸ Options ▸ Misc...` | `opts` | `opts`, `ijx`, `divzero` | both arms |
| 140 | `Edit ▸ Options ▸ Startup...` | — | `startup` | never |
| 351 | `Analyze ▸ Set Measurements...` | `meas` | `meas` | never |
| 381 | `Plugins ▸ Shortcuts ▸ Remove Shortcut...` | `shortcuts` | `shortcuts` | never |

`pristine` drives each row against the precondition exactly as `reset()` leaves it, so its cells
are what the reference would have recorded had the terms been present. `armed` supplies the other
arm each ruling owes: an options string for six of the rows, and for `Startup...` the **absence of
a file**, which is the re-drive its own ruling prescribed as the test of its residual doubt.

Five of the seven move something in the reference's arm and all seven do in the other. The two
that move nothing where the reference stands — `DICOM...` and `Startup...` — are the two
[#148](https://github.com/aseeber/PyFiji/issues/148) ruled `identity arm`, and this is what says
it was right about both.

## 2. The digest reaches one row, and the reason is not granularity

`Prefs.saveOptions` packs 41 booleans into `prefs.options` and `prefs.options2` and does nothing
else. Of what the seven rows write:

* **Four rows are outside it entirely.** `Page Setup...` writes seven private statics on
  `ij.plugin.filter.Printer`; `Set Measurements...` writes `Analyzer.systemMeasurements`,
  `precision`, `redirectTarget` and `redirectTitle`; `Remove Shortcut...` removes an element of
  `Menus.pluginsPrefs`; `Startup...` writes a file. No arm of any of the four moves `opts`.
* **The three `Options` rows are only partly in it.** `Conversions...` also writes
  `ImageConverter.doScaling` and `ColorProcessor`'s three weights; `Misc...` also writes
  `FloatBlitter.divideByZeroValue`, `IJ.debugMode` and `IJ.hideProcessStackDialog`.
* **And `saveOptions` is not even a complete reading of `Prefs`.** `calibrateConversions` is
  commented out of both `loadOptions` (`Prefs.java:600`) and `saveOptions` (`:633`) while its bit
  constant `CALIBRATE_CONVERSIONS = 1<<14` is still declared at `:62`;
  `fullRange16bitInversions` and `openDicomsAsFloat` appear in neither list at all. Three public
  statics on the class, two of these rows write them, and the class's own serialiser cannot see
  them. That is the `prefsx` term.

So the answer to the ticket's first bullet is not "each needs its own fields named because a
whole-digest key is coarse". It is that a whole-digest key would leave four rows with no cell and
three with a partial one.

**The ticket's own worry about a whole-digest key is separately true, and it is worth the number.**
39 of the 41 booleans are assigned somewhere outside `Prefs.java`, over 19 files, and **59 of the
424 corpus rows are backed by one of those classes**. An upper bound rather than a count — a class
is not a row, and 20 of the 59 are `ij.plugin.Selection` rows where only some arms write
`blackBackground` — but it is the right order for "a column many rows can move and no reader can
attribute". `opts` is therefore recorded as ij1's **two integers**, not a hash, and
`options_census.py` decodes the delta off `Prefs.java`'s own bit names:

| row and arm | the bits that moved |
| --- | --- |
| `Misc...`, pristine | `RUN_SOCKET_LISTENER 1>0` |
| `Conversions...`, armed | `WEIGHTED 0>1` |
| `DICOM...`, armed | `ROTATE_YZ`, `FLIP_XZ`, `IGNORE_RESCALE_SLOPE`, `FIXED_DICOM_SCALING`, all `0>1` |
| `Misc...`, armed | `USE_POINTER`, `REQUIRE_CONTROL`, `MOVE_TO_MISC`, `ENHANCED_LINE_TOOL`, `REVERSE_NEXT_PREVIOUS_ORDER`, `NON_BLOCKING_DIALOGS`, all `0>1` |

`Misc...`'s pristine reading is the one #155 deduced from the Recorder's pre-macro capture, now
measured directly: exactly one of the nine settings moves, and it is invisible to every watched
key.

## 3. The restore is the expensive half, and ij1 supplies most of one for free

Every term here lives in a Java static or a file, and `reset()` restores `Prefs.ijPrefs`, files
under the working directory, windows and window positions — none of which is a static. Measured as
the gap between a control row driven **before** the walk and a `<reset only>` sentinel driven
**after** it, in all four launches: **5 of the 10 terms leak in the pristine arm and 8 in the
armed one.** A row's own before/after pair cannot see this; a row that drives nothing can.

The cost is counted in the rows downstream. A term written at corpus row *i* is wrong for every row
after it:

| term | written at | rows it poisons |
| --- | --- | --- |
| `printer` | 86 | 337 |
| `conv` | 129 | 294 |
| `opts` | 134 | 289 |
| `meas` | 351 | 72 |
| `shortcuts` | 381 | 42 |
| | | **1,034** |

Against [#173](https://github.com/aseeber/PyFiji/issues/173)'s single term at 178.
`options_census.py --check` re-derives both figures off `command-effects.tsv` rather than trusting
the arithmetic.

**The cheap half of the repair is ij1's own and nobody had named it.** `Prefs.loadOptions()` is a
package-private no-arg static (`Prefs.java:551`) that re-derives all 41 booleans from `ijPrefs` —
the very table `command_effects.js`'s `restorePrefs()` already restores. One reflective call, and
it cannot drift from `saveOptions` because it is the same class's other half. It has to run
**first**, because it also calls `ColorProcessor.setWeightingFactors(0.299, 0.587, 0.114)` when
`weightedColor` is true (`:562-565`) and never restores 1/3 in the false branch.

The other half is thirteen writes plus a Vector and a file, and there is no way to shorten it:

`Prefs.calibrateConversions` · `Prefs.fullRange16bitInversions` · `Prefs.openDicomsAsFloat` ·
`ImageConverter.setDoScaling` · `ColorProcessor.setWeightingFactors` · `IJ.setDebugMode` ·
`IJ.hideProcessStackDialog` · `FloatBlitter.divideByZeroValue` · `Analyzer.setMeasurements` ·
`Analyzer.setPrecision` · `Analyzer.redirectTarget`/`redirectTitle`/`redirectImage` ·
`Analyzer.drawLabels` · `Printer`'s seven · `Menus.pluginsPrefs` ·
`<fiji>/macros/RunAtStartup.ijm`

`restoreStatics()` in the instrument is that list as code, and the **`<reset+restore>` row is the
proof rather than the claim**: in all four launches every one of the ten terms comes back to the
control's reading exactly, and the env table records `24 restored, 0 failed`.

Two of those writes are not field writes and that is the point of naming them:

* **`IJ.setDebugMode` is the setter or nothing.** It calls `LogStream.redirectSystem`
  (`IJ.java:143-146`), which replaces `System.out` and `System.err` with streams that write into
  ij1's Log window. A field write would clear the flag and leave the redirect standing, which is a
  state no user can reach.
* **`Menus.pluginsPrefs` is mutated in place, never replaced** — `Menus.savePreferences` and
  `installPlugins` both close over that object, the same reason `restorePrefs()` mutates `ijPrefs`
  rather than swapping it.

**ij1 has a partial version of this list and it is worth knowing how partial.**
`ij.macro.Functions.restoreSettings()` — the macro language's own `restoreSettings()` — is the
closest thing to an authoritative answer, and it reaches **7 of the 15** products above and **9 of
the 41** booleans. It never touches `Printer`, `Menus.pluginsPrefs`, the startup macro,
`Analyzer.drawLabels`, the redirect trio, or any of `prefsx`. And it carries an asymmetry against
its own capture: `saveSettings()` reads `Prefs.requireControlKey` and `Prefs.pointAutoMeasure` and
`restoreSettings()` writes back neither — and `Misc...` writes the first of those two. So even
ij1's own restore is incomplete against ij1's own save.

## 4. One term is put back by something that is neither the row nor the reset

In the `armed` arm, `Misc...` sets `IJ.debugMode` and `IJ.hideProcessStackDialog` in two adjacent
statements of the same method (`Options.java:74,86`). Both survive the next `reset()`. By the row
after that, `debugMode` reads `0` and `hideProcessStackDialog` still reads `1`. Identical in both
armed launches.

The only writer of `IJ.debugMode` in the whole v1.54p tree is `IJ.setDebugMode`, and its three
live callers are `Options.java:86` (this row), `Functions.java:4725`
(`setOption("DebugMode", ...)`) and `Functions.java:2970` (`restoreSettings()`).
`ImageJ.java:740` is command-line argument parsing and cannot run mid-launch. Which of the three
ran is **not measured here and is not guessed at** — a probe that would have settled it hung
under bare `jjs` and the answer was not worth a fifth launch.

What *is* measured is the shape, and it is worse than a leak: **a `debug` column would move for a
reason no row owns and be restored for a reason no reset owns.** A leak at least steps once and
stays; this steps and un-steps. `CONTEXT.md`'s hundred-and-nineteenth caution asks what puts a
reading back before it becomes a column, and this is the case where the honest answer is *something
does, and the harness cannot name it*.

## 5. Four corrections to the rulings, and two of them are about mechanism rather than value

**`Remove Shortcut...` removes the alphabetically first shortcut, not the first entry.** Its
ruling says the removal happens because `getNextChoice()` returns `""` and `contains("")` is true
of the first element of `Menus.pluginsPrefs`. Measured, `getNextChoice()` returns the Choice's
*selected item*: `addChoice("Shortcut:", shortcuts, "")` calls `Choice.select("")`, which is a
no-op for an absent item, so the selection stays at index 0 of `getShortcuts()` — and
`getShortcuts()` sorts `Arrays.sort(list, String.CASE_INSENSITIVE_ORDER)`
(`Hotkeys.java:182-196`). On this desktop index 0 is `*PNG...`, and `plugin02` is what goes. Same
count, different entry, and only the measured mechanism predicts which.

**`Menus.pluginsPrefs` holds four entries, not three.** The ruling cites
`docs/wayfinder/ij-prefs-audit.md:31-33` and reads three of the four lines that table has:
`plugin03` is `h,"*recent commands[9]",fiji.util.Recent_Commands`, which Fiji installs and stock
ij1 does not. A count taken from a citation one line short of the table it names.

**`isRedirectImage()` is `redirectTarget != 0`** (`Analyzer.java:313-315`), not a question about
whether the image has a window, and `redirect=second` moves it `0>1`. The instrument's own first
draft had it inert on every drivable arm, on a misreading of `setRedirectImage`'s null branch.

**`area mean min redirect=None decimal=3` is the identity arm, not a second reading.**
`AREA+MEAN+MIN_MAX` is 19, which is exactly this desktop's `systemMeasurements`, so the string
#155's Recorder captured re-ticks the current selection and `Analyzer.java:248`'s `old==new` holds.
The armed arm adds `perimeter` for that reason and reads `m=19>147`.

## 6. Two hazards, both cheap once known

**`getNextBoolean`'s macro key needs a trailing space.** `GenericDialog.isMatch` searches for
`" key "` (`:1356-1381`) and `IJ.run` passes the options string verbatim (`IJ.java:315`), so a
checkbox token at the very end of the string never matches. Every armed options string here ends
with a space, and `tests/test_options_census.py` asserts all six do — a comment would be one edit
from being undone. It is also why ij1's own Recorder emits a trailing space.

**A macro key is the label's first word, lowercased, truncated at `:`** (`Macro.trimKey`), so
`Print title` is `print` and `Print_actual size` is `print_actual` — the underscore in ij1's own
label is what keeps two checkboxes on one dialog from sharing a key. Both tokens are needed.

**And the launch deletes a file in the Fiji install.** `Startup...`'s other arm is
`<fiji>/macros/RunAtStartup.ijm` being absent, so the instrument backs it up before the walk and
restores it in a `finally` — a launch that dies must not leave the desktop changed. All four
launches ended with the file present at 0 bytes and its original mtime, and
`~/.imagej/IJ_Prefs.txt` byte-identical.

## 7. What #174 did not reach

* **Which of the three callers cleared `IJ.debugMode`.** §4. Named, not guessed.
* **Whether any of the ten terms should be a key at all.** This census prices them; the decision
  is [#202](https://github.com/aseeber/PyFiji/issues/202)'s, and the `reset()` requirement is now
  two tickets deep rather than one.
* **The 59-row bound is a bound.** Narrowing it to rows that actually assign one of the 41 means
  reading 13 classes' arms, which is a different ticket's worth of work.
* **`Prefs.blackBackground` is one of the 41 and it changes pixels**, which is
  [#189](https://github.com/aseeber/PyFiji/issues/189)'s subject and deliberately not touched
  here. What this census adds to it is the restore: `loadOptions()` puts `blackBackground` back
  along with the other 40.
