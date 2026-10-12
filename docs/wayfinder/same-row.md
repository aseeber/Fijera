# `addToSameRow`: a mechanism that was arithmetic, and two filings nobody had checked

[#525](https://github.com/aseeber/PyFiji/issues/525). **No Fiji was launched, no `jjs` was
run and no reference was taken**: every figure here comes off
`docs/wayfinder/command-effects.tsv`, the pinned 1.54p tree under `build/ij1src/`, and this
package's own source and instruments.

The ticket asked for four `GenericDialog` widgets and got one, two defects and a line.

---

## 1. The finding: a refusal sentence can price an arithmetic as a measurement

`GenericDialog.addToSameRow` entered `command_survey.MECHANISM_NAMES` with
[#314](https://github.com/aseeber/PyFiji/issues/314) and the sentence it entered with was
argued carefully:

> `arrange_grid` refuses an unmeasured layout by name rather than inventing one, and no
> dialog this repository has measured puts two components on one row.

Every clause of that is true. It is also the wrong question. `addToSameRow` is two booleans
(`GenericDialog.java:1096-1097`) and ten statements of `GridBagConstraints` in **five `add*`
methods of the same class** — `:161-178`, `:266-283`, `:546-556`, `:742-751`, `:797-803` —
plus one read at `:1551`. All of them are inside `ij.gui.GenericDialog`, a class
`ij1/generic_dialog.py` already held two thousand lines of. There was nothing to measure;
there were lines to transcribe.

What *was* missing is one constant. `arrange_grid` resolved `REMAINDER` against
`NCOLUMNS = 2`, a number written in #37 with the comment *"not a `GridBagLayout` limit — but
the shape every `add*` here builds"*. That comment was right about every dialog built up to
this one. `generic_dialog.column_count` replaces it with `GridBagLayout.GetLayoutInfo`'s own
first pass: walk each row, count a `REMAINDER` cell as **one** column, take the widest row.
Every measured dialog in this tree still derives 2.

**The test for the general case is whether the absent lines can be cited in ij1.** They can
here; they cannot for `addSlider`, `addTextAreas` or `addPanel`, where what is absent is a
peer *size* — a row in `docs/wayfinder/awt-peer-metrics.tsv` that only
`tools/awt_dialog_peers.js` can produce. Those three stay in the queue. The entry
`GridBagLayout's column-growth pass`, which this mechanism was always read beside, stays too:
its rule lives in `java.awt.GridBagLayout` and nowhere in ij1.

---

## 2. The two rows, and what each cost

| row | calls on its `GenericDialog` | what was missing |
|---|---|---|
| `Edit ▸ Selection ▸ Enlarge...` | **10** of the 15 in the source; 13 on a scaled image, 15 when x and y differ | the flag, then `dialogItemChanged` and `updateWarning` |
| `Image ▸ Properties...` | 19 | the flag, then twelve more `add*` calls and thirteen reads |

**`Enlarge...` reproduces `command-effects.tsv:118` whole on both specimens** —
`img.roi=0:32,32,16,16>0:17,17,46,46` and `prefs=(+.enlarger.distance=15.0,
+.enlarger.pixels=false)` — which was the half #314 could already grade through
`enlarge255`. What the click adds is everything between `RoiEnlarger.run:22` and `:39`: the
two guards, `getNextNumber` reading the field's own default text back (`:1203-1205`, so the
stored `float` comes back rather than the text re-parsed), and `showDialog:91`'s division by
`pixelWidth`.

Its dialog needs **three** columns — *Enlarge by*, its field, and the units message riding
beside them — and **its picture does not draw**. The *Enter negative number to shrink*
message spans all three and needs 231 px against 199 at seven per character, 386 against 304
at twelve; a zero-width measurer lays it out at 52x102. That is `arrange_grid`'s
column-growth raise, which six rows already reach, and this is the seventh and the first on a
label `executer.is_built` answers **true** for.

**#502 is the ruling that makes those two compatible.** Under macro options
`GenericDialog.show_dialog` returns at `:1509-1512`, before `_add_buttons` and before
`layout`, so the arm every committed cell was measured on never asks the question — which is
what that ticket said in as many words when it moved `File ▸ Page Setup...` and
`Analyze ▸ Analyze Particles...` out of `MENU_GAPS`: *"both rows were `MENU_GAPS` entries on
a layout pass their measured arm never reaches"*. The cell is reproduced; the picture waits
on a mechanism already in the queue. `tests/test_selection_rows.py` pins all three measurers.

**`Properties...` reproduces `:165`, which is `after=-` on both specimens.** An empty cell
cannot tell a working row from a row that returned at statement one, so the test witnesses
the `answers` list `apply_properties` is handed as well as asserting the fixed point. Its
dialog needs **four** columns — three of its rows are *label, field, label, field* — and its
button row is the first anywhere in this project to take `:1551`'s `REMAINDER` arm, because
`addToSameRowCalled` is set by any call and never cleared.

**And it is the control for its own pair.** It lays out at 279x351 at seven px per character
and 424x351 at twelve, and refuses under the **zero-width** measurer alone — 39 px against 38
on `setInsets(5, 20, 0)`'s `Global` checkbox, which is #302's one-pixel margin on the one
measurer that is not a reading of any real font. So the two rows one ticket landed sit on
opposite sides of `arrange_grid`'s raise, under opposite measurers. There is no better
available statement that the verdict there is a property of the **text metric** rather than
of the dialog.

### One `showDialog` statement is dead and ij1 knows it

`:1508` clears `addToSameRow` three statements above `:1545`'s `if (addToSameRow)`, so the
documented *"call `addToSameRow()` before `showDialog()` and the buttons appear to the right
of the previous item"* cannot happen. `docs/wayfinder/imagej1-ui-inventory.md` already
recorded that as a 1.54u quirk; it is 1.54p's too. The branch is transcribed and commented as
dead, because its `else` arm's `gridy++` is what every measured dialog takes and the pair
reads as a coin-toss without it.

---

## 3. The two setup-flag defects, and the third one behind them

[#507](https://github.com/aseeber/PyFiji/issues/507) found two lines carrying ij1's line
number as their comment and ij1's statement nowhere:

    ScaleDialog.java:21      return DOES_ALL+NO_CHANGES;            scale_dialog.py   return 0
    Calibrator.java:50       return DOES_ALL-DOES_RGB+NO_CHANGES;   calibrator.py     return 0

A flag word of `0` clears `NO_IMAGE_REQUIRED` **and** every type bit, so
`PlugInFilterRunner.check_image_plus` refused both rows — and `wrong_type` builds its message
out of the same flags, so the box named no accepted type at all. Neither row reached the
widget its `MENU_GAPS` entry names.

**Fixing the flag word alone would have traded a wrong refusal for a `TypeError`.** Both
classes had ij1's `run(ip)` where `PlugInFilterRunner._call` passes
`run(plane, roi=…, mask=…, snapshot=…)`, and that second defect is only reachable once the
first is fixed. `ij.plugin.filter.ImageProperties` had it too. All three are fixed on this
commit, which is #518's lesson applied in advance: that ticket landed `Analyze ▸ Measure` and
every click became an `IJ.logs` entry inside `Executer.run`'s `catch (Throwable)`.

With both halves fixed, **#507's two unverified filings are confirmed by measurement**:
`Set Scale...` stops at `GenericDialog.addPanel` (`ScaleDialog.run:71`) and `Calibrate...` at
`GenericDialog.addTextAreas` (`Calibrator.showDialog:98`).
`tests/test_plugin_filter_flags.py` drives both through the runner, because both labels are
still `MENU_GAPS` entries and a *click* never reaches either class.

### The oracle that would have caught it

`tests/test_plugin_filter_flags.py` parses every `setup(String, ImagePlus)` out of the pinned
ij1 tree and every `setup(self, arg, imp)` out of `src/pyfiji/ij1`, folds the ones whose
single `return` is a constant, and compares. Neither number is written down.

    compared    10    both sides fold
    java_only    0    ij1 folds, the port does not -- where both of #525's defects sat
    port_only    2    the port spells the bits out where ij1 reads a field
    neither     21

`port_only` is `lut_applier` and `image_math`, both deliberate. The split is pinned so a
third one has to be noticed.

---

## 4. The nine labels that stay, and why they are not the same question

| widget | labels | what is absent |
|---|---|---|
| `addSlider` | `Gamma...`, `Make Circular Selection...`, `Remove Outliers...`, `Rotate... `, `Translate...` | a `java.awt.Scrollbar` peer size |
| `addTextAreas` | `Calibrate...`, `Convolve...` | a `java.awt.TextArea` peer size, twice, in a nested container |
| `addPanel` | `Convert...`, `Set Scale...` | a `java.awt.Panel` of widgets the *caller* builds |

`generic_dialog.slider_parameters` has been the whole of `addSlider`'s arithmetic since
[#431](https://github.com/aseeber/PyFiji/issues/431), measured against
`docs/wayfinder/rotator-reference.tsv`'s `slider` group — which is the sharpest statement of
the split this ticket drew: the arithmetic of the widget this project has **not** built was
transcribed long before `addToSameRow` landed, and the arithmetic of the one it
refused had never been written down at all.

Two of the nine would not reach their widget even if it existed, and both were measured by
#507 rather than read: `Gamma...` needs `ImageMath.getGammaValue` written first, and
`Remove Outliers...` refuses two statements above its dialog and additionally wants the
uncalibrated-statistics door at `ImagePlus.java:1111-1117`.

**Both of those second obstacles landed at
[#556](https://github.com/aseeber/PyFiji/issues/556)**, and this paragraph is the only
place in the tree that had named *both* before either was paid — #507 measured them where
the two refusal sentences each named only its own. The door and the gamma arm are spelled
here as a file and a line rather than as `Class.method`, because `claim_audit` reads an
identifier in committed prose as a live claim and a retired one is still a spelling.

`tools/awt_dialog_peers.js` is the instrument that would close the first two rows of that
table. `tools/fiji_locks.py --census` files it under **neither** lock, so it is a JVM run
nobody has made rather than desktop work — which is worth stating precisely, because *"needs
the screen"* and *"needs a measurement"* are different refusals and only the second applies
here.

---

## 5. What moved

| pin | before | after |
|---|---|---|
| mechanism queue, labels | 83 | **81** |
| `command_survey.MECHANISM_NAMES` | 35 | **34** |
| `mechanism_reach.SITES` | 35 | **34**, 6 rows out and 0 in, `git diff --numstat` `0 6` |
| `port_barrier` MODULES/REFUSING_DEFS/WHOLE_BODY | 266/299/96 | 266/299/**95** |
| `silent_arms.ROW_EXPOSURE` | 168 | **170** |
| `BACKLOG_ROWS` / `BACKLOG_GROUPS` | 125 / 42 | **123** / 42 |
| `TICKETS` / `_BY_CLASS` / `_BY_SUBMENU` | 46 / 26 / 20 | **45** / 26 / **19** |
| `is_filter` rows | 89 | **90** |
| `check_sweep` population | 60 | 60 |

Three of these are worth a sentence each.

**`ROW_EXPOSURE` rises on a landing and that is the honest reading.** Both rows left
`MENU_GAPS`, so `exposure['declared']` fell 66 → 64 while `exposure['rows']` held at 234:
each row crossed from the declared half of a named-absence module to the undeclared half.
Both modules really do still decline things their now-running rows can walk into —
`roi_enlarger`'s distance-map routes, `image_properties`' `setGlobalCalibration`. A row that
runs is not a row with no refusal in front of it.

**`TICKETS_BY_SUBMENU` moves for only the second time in twenty-five landings, and
`BACKLOG_GROUPS` does not move with it.** `Edit > Selection @ invariant` holds twenty-one
backlog rows; twenty are `ij.plugin.Selection`, which `ticket_key` sends to its own class key
because the class spans. So the **group** survives on rows the **ticket** never contained.

**`port_barrier` is `0, 0, -1`.** `add_to_same_row` left both def counts and
`roi_enlarger.RoiEnlarger.dialog_item_changed` arrived in the first — a listener whose
`e != null` branch is refused by name rather than written as dead code, which is
`specify_roi.NO_EVENT_SOURCE`'s treatment of the same absence. So building a row added a
refusal at a line no PyFiji dialog can reach, because nothing in `ui/` calls
`generic_dialog.notify_listeners` at all.

---

## 6. What is not measured, and is said rather than assumed

No committed reference has a **drawn** *Enlarge Selection* or *Properties* dialog. The
three- and four-column geometries below are ij1's rules applied to peers this project has
measured; they are not graded against a screenshot, and
`docs/wayfinder/dialog-position.md` measures no dialog with two components on a row. What
*is* graded is `command-effects.tsv:118` and `:165`, on both specimens, which is the whole of
what either row does.
