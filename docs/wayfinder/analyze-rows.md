# `Analyze`'s four remaining rows — four classes, four widgets, and not one line of arithmetic between them and a click

[#301](https://github.com/aseeber/PyFiji/issues/301). The four rows this menu had left at the
invariant tier are `Analyze Particles...`, `Calibrate...`, `Distribution...` and
`Set Scale...` (`Menus.java:211`, `:219`, `:213`, `:218`). **All four refuse, all four stop
inside `ij.gui.GenericDialog`, and no two stop on the same call.**
(~~*All four refuse*~~ — true from #301 to
[#553](https://github.com/aseeber/PyFiji/issues/553), which built `GenericDialog.addPanel`
and made `Set Scale...` run. **All four run** as of
[#598](https://github.com/aseeber/PyFiji/issues/598), and the fourth is the one that did
not stop inside `GenericDialog` at all. §0a is the table read back.) No Fiji was launched, no
`jjs` was run and no reference was taken: every figure below comes off
`docs/wayfinder/command-effects.tsv`, `docs/wayfinder/ij-prefs-fixture.txt` and the pinned
1.54p tree under `build/ij1src/`.

The modules are `src/pyfiji/ij1/particle_analyzer.py`, `ij1/calibrator.py`,
`ij1/distribution.py` and `ij1/scale_dialog.py`; the evidence is
`tests/test_analyze_rows.py`.

| | before | after |
| --- | --- | --- |
| rows of this menu that are answered | 0 of 4 | **4 of 4** — 0 run, 4 `NeedsMechanism` |
| new mechanism names | — | **2** — `GenericDialog.addTextAreas`, `ij.gui.HistogramWindow` |
| purpose-built references taken | — | **0** |

## 0. The finding, in one table

Not one of these four rows is stopped by anything it computes. Every one of them reaches its
dialog, seeds it with ij1's own rules, and stops on a widget:

| row | class | lines | stops at | the mechanism |
| --- | --- | --- | --- | --- |
| `Analyze Particles...` | `ij.plugin.filter.ParticleAnalyzer` | 1244 | `showDialog:360` | `GenericDialog.addCheckboxGroup` (#307) |
| `Calibrate...` | `ij.plugin.filter.Calibrator` | 486 | `showDialog:98` | **`GenericDialog.addTextAreas`** |
| `Set Scale...` | `ij.plugin.filter.ScaleDialog` | 209 | `run:71` | `GenericDialog.addPanel` (#335) |
| `Distribution...` | `ij.plugin.Distribution` | 191 | `run:117` | **`ij.gui.HistogramWindow`** |

**Pricing this menu by its classes gets the answer upside down**, which is #365's and #335's
recurring finding and this ticket's fourth instance. The largest class here is a wand tracer,
a flood filler and an ellipse fitter, and it stops on a checkbox grid. The smallest reaches
its last statement but one. Three of the four are the `PlugInFilter` shape and the fourth is
a plain `PlugIn`, and the interface predicts nothing either.

**Two of the four widgets were already in the queue.** So a menu of 2130 lines of Java cost
two names, both of them widgets, and the count of *rows* refusing on the two older names went
from two to three (`addCheckboxGroup`) and one to two (`addPanel`).

### 0a. Two of the four widgets have since been paid, and only one row came back

| row | the mechanism in #301 | where it is now |
| --- | --- | --- |
| `Analyze Particles...` | `GenericDialog.addCheckboxGroup` | built (#378); the row **runs** as of [#564](https://github.com/aseeber/PyFiji/issues/564) — `particle-rows.md` |
| `Calibrate...` | ~~`GenericDialog.addTextAreas`~~ | **runs** as of [#562](https://github.com/aseeber/PyFiji/issues/562); what is left is `ImagePlus.setGlobalCalibration` on a *ticked* Global checkbox, which ADR 0007 §7 owns and no macro reaches — `text-area-rows.md` §3 |
| `Set Scale...` | `GenericDialog.addPanel` | built ([#553](https://github.com/aseeber/PyFiji/issues/553)); the row **runs** |
| `Distribution...` | ~~`ij.gui.HistogramWindow`~~ | **runs** as of [#598](https://github.com/aseeber/PyFiji/issues/598); the name is retired and the ticket paid for the half nobody had diffed — `histogram-rows.md` §11 |

~~**Four rows, four widgets, two widgets paid, one row running.**~~ ~~**Four rows, two widgets
paid and three rows running**, after [#562](https://github.com/aseeber/PyFiji/issues/562)
and [#564](https://github.com/aseeber/PyFiji/issues/564).~~ **Four rows, four mechanisms
paid, four rows running**, after [#598](https://github.com/aseeber/PyFiji/issues/598) — and
it took four tickets over 297 to take them one at a time. The ratio is the table above read
back after 263 tickets, and it is worth more than any one of the four landings: a mechanism
is paid when somebody builds it, and a *row* comes back only when nothing else was standing
behind the name. `Analyze Particles...` had an analysis behind it and `Set Scale...` had
nothing — which #301 could not have known, because the whole of what it measured was where
each row stops first.

**And the analysis was a ticket rather than a mechanism, which is the part the table could
not express.** The thing behind `Analyze Particles...` was never a missing *class*: the wand,
the polygon filler and the statistics engine were all here, and what was missing was the
1244 lines that drive them. So the row came back when somebody wrote those lines and not
when anybody built anything — and the one piece of ij1 the landing had to finish,
`FloodFiller.particleAnalyzerFill`, had been deferred four tickets earlier *on the grounds
that its caller would decide its interface*. It did. `particle-rows.md` §6.

`Set Scale...`'s own landing is the sharper half. `GenericDialog.addPanel` turned out to be
nine statements of `GridBagConstraints` and not the obstacle at all: what a caller hands that
method is a `java.awt.Panel` **plus a listener of its own**, and the four labels on the name
split on whether the listener had a door in this port. `ScaleDialog`'s writes four of its own
dialog's fields and `BatchConverter`'s and `BatchProcessor`'s open a folder chooser, so one
label ran and three re-filed onto `ij.io.DirectoryChooser`. `docs/wayfinder/batch-rows.md`
§8 is the other end of that — and [#561](https://github.com/aseeber/PyFiji/issues/561) built
the chooser, so two of those three run and two of the four labels now stop at
`GenericDialog.addTextAreas`. All four of `addPanel`'s labels have left the name they were
re-filed onto, which is the fullest account this tree has of what *one* mechanism retiring
does to the next.

**And the row that runs still cannot draw.** `run:75`'s 38-character message spans two
columns its four fields make narrower, so a *click* reaches `generic_dialog.arrange_grid`'s
column-growth raise under all four of this tree's measurers — 280 px needed against 227 at
seven per character, 470 against 362 at twelve, 227 against 194 under live `QFontMetrics`,
and under the zero-width measurer the *Global* checkbox instead at 49 against 38. #502 is the
ruling that makes that compatible with *the row runs*: under macro options
`GenericDialog.showDialog` returns before `pack()`, so the arm `command-effects.tsv:354` was
measured on never asks. `Edit ▸ Selection ▸ Enlarge...` is the precedent and this is the
second label on it.

## 1. `Set Scale...` and `Calibrate...` — two empty cells that mean different things

`command-effects.tsv:354` and `:355` are both `OK` with `after=-` and `obs=-` on both
specimens, 10/10 ms and 8/9 ms. That is `--pane tier`'s `silent` predicate, and the two rows
are on opposite sides of what it cannot see.

### 1a. `Set Scale...` is a fixed point of its own arithmetic

`scale_dialog.apply_scale` is `run:87-108`, and on ADR 0014's precondition every one of its
writes writes back what was already there:

    roi 32,32,16,16 is a RECTANGLE, so :45 takes max(16.0, 16.0) = 16.0
    the specimens are uncalibrated, so :50's isCalibrated is false and known stays 0.0
    the defaults are therefore  measured=16.0  known=0.0  aspect=1.0  unit=pixel
    :92's `known<=0.0` fires, so the unscale arm writes 1.0/1.0/1.0 and the unit "pixel"
    :109's `!cal.equals(calOrig)` is false -- every field already held that value

So there is no `setCalibration`, no `imp.changes = true`, and no repaint that moves a key.
`tests/test_analyze_rows.py` grades that with a `Calibration` equality, which is the same
shape #316's `Coordinates...` needed and for the same reason: an empty cell is what a
*working* row and a row that returned at statement one both produce, so the arithmetic has to
be graded somewhere the cell cannot reach.

**Two of the four fields it seeds are read off the selection**, which is the part an empty
cell hides entirely: a 16×16 rectangle makes *Distance in pixels* 16 and an image with no
selection makes it 0. The row's output is a function of the selection; its measured output is
a fixed point of that function. Different claims, and only the second is in the cell.

### 1b. `Calibrate...` is a no-op arm that still runs the whole method

With *Function* at **None** — the shipped default — `calibrate:151-197` sets the function to
`NONE`, sets the value unit, and then `:196`'s `if (!cal.equals(calOrig))` is false on an
uncalibrated image. The plot arm at `:213` cannot fire either, because its first conjunct is
`function!=Calibration.NONE`. That matters: the arm behind it is `ij.plugin.frame.Fitter.plot`,
a whole window, so *Function: None* is the one setting that keeps this row from opening one
and it is the default.

## 2. `Analyze Particles...` — the cell is one term, and it is the half of a pair that ran

> **[#564](https://github.com/aseeber/PyFiji/issues/564) built this row** and
> `docs/wayfinder/particle-rows.md` is its account. Everything in this section is unchanged
> and was written from a reading of ij1 rather than from a drive; what that ticket added is
> the drive, plus the one thing this section gets *wrong by omission* — "no `rt` term" has a
> cause, and the cause is a **window** rather than an option (`particle-rows.md` §1).

`command-effects.tsv:348` is `OK` on both specimens, 11 and 12 ms, and the whole observable is
`img.roi=0:32,32,16,16>none` on each. No `rt` term, no window, no pixel.

Two statements in two methods explain it:

* `analyze:650` is `imp.deleteRoi()`, unconditional, after the scan loop.
* `run(ImageProcessor):282` is `if (slice==imp.getStackSize())`, and **inside that guard** is
  `if (saveRoi!=null) imp.setRoi(saveRoi);` — the restore that `setup:258` saved it for.

ADR 0014's arm answers **No** to *Process Stack?*, so `processStack` is false,
`PlugInFilterRunner` calls `run` once, and `slice` is 1 while `getStackSize()` is 17 on
specimen a and 16 on specimen b. The guard is false on both. **The row's entire measured
effect is the half of a save-and-restore pair that executed.**

`particle_analyzer.restores_selection(slice, stack_size)` is that comparison, one line, and it
is the oracle: `(1, 1)` is true and `(1, 17)` is false. The reference measured two stacks and
no single-slice image, so the cell proves the defect and cannot show the case where it does
not happen. ADR 0001 is fidelity to a running Fiji, so this port reproduces it rather than
fixing it.

### 2a. The nine checkboxes open four-ticked on this desktop and one-ticked on a fresh install

`staticOptions` is `Prefs.getInt("ap.options", CLEAR_WORKSHEET)` (`:98`), and
`docs/wayfinder/ij-prefs-fixture.txt:151` is `ap.options=264257`:

    264257 = 262144 + 2048 + 64 + 1
           = OVERLAY | ADD_TO_MANAGER | CLEAR_WORKSHEET | SHOW_RESULTS

So *Display results*, *Clear results*, *Overlay* and *Add to Manager* open ticked on the
team's desktop where the class default ticks only *Clear results*. That is
[#370](https://github.com/aseeber/PyFiji/issues/370)'s inverted-default finding again, and it
is the second ticket in a row to produce one — `prefs.AP_OPTIONS` carries the arithmetic and
`particle_analyzer.checkbox_states` is the derivation.

**It changes nothing about this row's cell**, and saying so is the point of measuring it. The
reference drives through `IJ.run`, where `getNextBoolean` answers *is this label in the options
string* and none of them is, so every box reads clear whatever the file says. The preference
decides what a **user** of this desktop would have seen; the instrument's arm decides what the
cell recorded. #370 is the ticket that separated those two readings and this is the first to
inherit the separation rather than discover it.

### 2b. `ap.options` is the first key here that is reachable by neither `Prefs.set` nor `savePluginPrefs`

`Prefs.set(String,…)` refuses a key without a dot and stores under `"."+key`
(`Prefs.java:226-233`); `Prefs.getInt` reads the bare name. `ap.options` has no dot, so it is
round-tripped by `ParticleAnalyzer.savePreferences`' own `prefs.put(OPTIONS, …)` at `:1241`,
called from `Prefs.savePreferences:516`. It therefore sits in the file's **undotted** block
beside `measurements` and `fps`, where every other plugin preference this repository has
audited sits in the dotted one.

## 3. `Distribution...` — the one cell here that is a whole image, and it is not a function of the image

`command-effects.tsv:350` is 103 and 99 ms against 8–12 for the other three, and the two
specimens agree **to the digest**: `img.w=300`, `img.h=246`, `img.bd=24`, `img.px=b274536f`,
`img.labels=35b210c7`, `img.prop=2:03bf2225`.

`img.px` is the same on a 64×64×17 8-bit specimen and a 96×64×16 16-bit one because
`Distribution.run(String)` reads `ResultsTable.getResultsTable()` and never looks at the
image. The two specimens differ in width, height, depth, bit depth, LUT, threshold and
overlay, and the plot is byte-identical because the harness seeded both with the same two-row
table (`rt=2` in each precondition).

**It is the only row of the four whose cell is a reading of application state that is not the
front image**, and the two silent rows are the contrast: theirs are empty because they wrote
back what they read, and this one's is full because it read somewhere else.

`front=s.tif>X Distribution` is the second half of the same fact — the new window takes the
front — which is the harness's per-row reset's problem and not this class's, but it is what a
103 ms cell costs the rows around it.

### 3a. ~~Everything above `:117` is transcribed and runs~~ — the whole row runs

**[#598](https://github.com/aseeber/PyFiji/issues/598) built `ij.gui.HistogramWindow`'s
second constructor and the drawing behind it, and this row produces `b274536f` on both
specimens.** `tests/test_distribution.py` is the grading and
`docs/wayfinder/histogram-rows.md` §11 is the finding.

`stats` (`:145-189`), Scott's-rule binning (`:100-106`), the column lookup and
`image_statistics.stack_statistics` were all here and all graded before it, which is why
this row was **one constructor short of its cell** rather than one dialog short of starting
— the opposite end of this menu from `Analyze Particles...`. `ij.gui.HistogramWindow` was
named for the class because everything below `:107` is one of its three arguments and
nothing else consumes any of it.

**The struck heading was two statements too generous and nobody could tell.** `:72` was
`gd.was_canceled()` with parentheses on a property, which is a `TypeError` — and no test
could reach it, because the refusal thirty statements below was the only thing any of them
drove. The four statics at `:19-22` were assigned to locals rather than to the fields, so
the dialog opened on *Area* however many times it had been used. Both are #598's and both
are the same shape: *a row that refuses past a defect is a row whose statements above the
refusal are unchecked.*

**`ij.gui.HistogramWindow` is retired with this row** — the tenth `MECHANISM_NAMES` entry
paid in full, and the only one paid by two tickets twenty-nine apart, because its two labels
took two different constructors. `Analyze ▸ Histogram` left it at
[#569](https://github.com/aseeber/PyFiji/issues/569) through `:57-72`, which draws nothing;
this one leaves through `:103-107`, which draws everything.

`ij1/image_statistics.py:119` had already listed `histYMax` among the fields it does not
carry — *"Fields for `ij.gui.HistogramWindow` and `ij.plugin.filter.ParticleAnalyzer`, neither
of which PyFiji has"* — so this ticket turned a note written one class over into a queue
position rather than discovering anything.

### 3b. Two text listeners, and PyFiji has no publisher for either

`:60-69` hangs `this` on the *or specify bins* and *and range* fields as a `TextListener`;
`textValueChanged` unticks *Automatic binning* the moment either is edited.
`generic_dialog.notify_listeners` is transcribed and **nothing in `ui/` calls it** — the
finding `ij1/specify_roi.py:46` and `ij1/resizer.py:88` already carry — so the registration is
transcribed as the two field references it needs and `distribution.text_value_changed` is the
listener's body graded as a function. It **only ever clears**: typing a value and typing the
original back leaves the box off, which is why ij1 captures the two `default*` strings at
`:50-51` before the fields exist.

## 4. The `sealed` walk said `Set Scale...` was not waiting, and it was the parser

~~This section is history as of [#553](https://github.com/aseeber/PyFiji/issues/553)~~, which
built `GenericDialog.addPanel`, retired it from the vocabulary and made this row run. What it
records is a defect in the *walk* and that half is live: `Tree._sibling_bases` is still the fix
and the thirty-three classes below are still thirty-three.

`tools/mechanism_reach.py`'s `second-reading:` clause fired the moment `scale_dialog.MENU_GAPS`
landed: the port said the row waits on `GenericDialog.addPanel` and the `sealed` walk ruled the
row out. #193 left that clause at zero of 88 and this was the first contradiction since.

The cause is one line of ij1 and one gap in the scan. `ScaleDialog.java:66` is

    SetScaleDialog gd = new SetScaleDialog("Set Scale", scale, length);

and `SetScaleDialog extends GenericDialog` is declared at `:134` of **the same file**.
`Tree._classes` is one class per `.java` path, so `SetScaleDialog` had no node,
`_resolve` answered `None`, and `gd.addPanel(...)` five lines later was not an edge at all.
`Tree._sibling_bases` is the fix: a class declared beside another in one file resolves to its
declared base, which is plain Java — a call on a variable of type `S` where `S extends B` is a
call to `B`'s method unless `S` overrides it, and an override is a method `S` declares.

**Thirty-three such classes exist in the pinned tree and six of them land**:
`SetScaleDialog → GenericDialog`, `LutWindow → ImageWindow`,
`ColorGenerator → ColorProcessor`, `PlotsCanvas → ImageCanvas`, `Plots → ImagePlus`,
`PixelInspector → PlugInFrame`. The other twenty-seven either declare no `extends` or extend
`java.awt` and `java.util` classes ij1 does not contain.

This is the **third** edge the `second-reading:` clause has found, after #321's missing
`super(` and #331's package-qualified `new`, and the pattern across the three is worth
recording: every one of them was a shape the scan could not spell, found by a row saying it
waited on something the walk said it could not reach. The witness now resolves at
`ScaleDialog.run:71`, the line the refusal cites.

**Two of the six are `Plots` and `PlotsCanvas`**, which
[#290](https://github.com/aseeber/PyFiji/issues/290) named as the reason `Analyze ▸ Gels`'
second gap could not become a mechanism entry. That ruling is untouched — the classes still
have no node, and what resolves is a *variable's declared type* — but the edges a walk lost on
the way past them are back.

## 5. A `_refuse` helper costs a `def` its raise, and two instruments disagree about that

`batch_converter._refuse`'s contract is real: a `MENU_GAPS` row hands its sentence to
`NeedsMechanism`, and a helper keeps the class door saying the same one rather than a second
spelling that can drift. Three of these four modules had one in their first draft.

All three are gone, because `port_barrier.barrier` asks whether a `def`'s body can reach a
`raise NotTranscribed` **in PyFiji's own call graph**, and a method that delegates to a helper
reads as *built*. That is what made `ScaleDialog.run` a barrier and what the `sealed` walk then
sealed on. So the cheapest way to satisfy both instruments is to raise where the statement is,
and the identity the helper was protecting is bought instead by naming the module constant in
both places — which `ij1/calibrator.py` does from the other side, with no constant of its own
at all: its raise comes out of `generic_dialog.GenericDialog.add_text_areas`, so the two doors
share one object.

## 6. What this ticket added below the rows

* `prefs.AP_OPTIONS` — the nine checkboxes, and the first undotted plugin key here.
* `curve_fitter.FIT_LIST` — all twenty-five fit names, sliced to fourteen by
  `calibrator.function_list` because `Calibration`'s gate stops at `EXP_RECOVERY` and ij1 says
  so in a comment at `Calibrator.java:28`.
* `generic_dialog.GenericDialog.add_text_areas` — a refusal, `add_to_same_row`'s sibling, and
  the second widget kind that module cannot place.
* `generic_dialog.GenericDialog.get_string_fields` — `get_numeric_fields`' four-line twin,
  which `Distribution:65` is the first caller of.
* `scale_dialog.get_decimal_places` — `ij.util.Tools`', through `image_plus.java_double_string`
  because `""+n` is `Double.toString` and Python's `repr` is not it. Its `E` arm returns **-2**,
  which `IJ.d2s` reads as *use scientific notation*.
* `mechanism_reach.Tree._sibling_bases` — §4.
