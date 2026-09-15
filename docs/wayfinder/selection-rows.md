# `Edit ▸ Selection @ invariant` — four rows, four classes, four stopping points

[#314](https://github.com/aseeber/PyFiji/issues/314). `Enlarge...`, `Scale... `,
`Specify...` and `Straighten...` are the four rows of `Edit ▸ Selection` that
`ij.plugin.Selection` does **not** back (`IJ_Props.txt:84`, `:87`, `:89`, `:90`). Three are
transcribed and run; the fourth refuses by naming `GenericDialog.addToSameRow`. No Fiji was
launched and no reference was taken: every figure below comes off
`docs/wayfinder/command-effects.tsv` and the pinned 1.54p tree.

The modules are `src/pyfiji/ij1/roi_enlarger.py`, `roi_scaler.py`, `specify_roi.py` and
`straightener.py`; the evidence is `tests/test_selection_rows.py`.

---

## 1. The unit is what makes these four strangers

Every other submenu ticket this campaign has landed found rows that shared something.
`Plugins ▸ Utilities`' seven shared a window ([#321](https://github.com/aseeber/PyFiji/issues/321)),
`File ▸ Import`'s seven shared a 224-byte TIFF ([#331](https://github.com/aseeber/PyFiji/issues/331)),
`Image ▸ Color`'s six shared a type guard ([#335](https://github.com/aseeber/PyFiji/issues/335)),
`Process ▸ Batch`'s four shared three mechanisms across three classes
([#340](https://github.com/aseeber/PyFiji/issues/340)).

These four share the menu and nothing else, and the reason is the **ticket unit** rather
than the submenu: `Edit ▸ Selection` has twenty-four rows, twenty of them are one class, and
ADR 0014 gives that class its own ticket. What is left over is the residue — four classes
with one row each, which is the shape a submenu ticket takes when the submenu's own subject
has been lifted out of it.

| row | class | lines | measured cell | answer |
| --- | --- | --- | --- | --- |
| `Enlarge...` | `RoiEnlarger` | 277 | `img.roi` and two new prefs keys | **refuses** at the dialog |
| `Scale... ` | `RoiScaler` | 171 | `img.roi` as a polygon, `undo=8` | runs |
| `Specify...` | `SpecifyROI` | 225 | nothing at all | runs |
| `Straighten...` | `Straightener` | 260 | a log line and an abort | runs |

**The one that refuses is the one with the least arithmetic behind it**, which is the
ticket's first finding and the one a reading of the class sizes gets backwards.
`Straightener` is 260 lines of cubic-spline resampling and it runs — its click reaches line
17. `RoiEnlarger` is 277 lines of distance maps and it does not, because the eight lines
that decide its cell sit behind a dialog whose third statement PyFiji cannot lay out.

`BACKLOG_ROWS` falls 250 → 247: three rows leave and `Enlarge...` stays, where #340's four
rows all stayed. Two four-row submenu tickets landing one after another, one moving the
backlog by nothing and one by three — which is as close as this campaign has come to a
control for *"do not read the backlog count as the oracle"*.

---

## 2. `Scale... ` — a polygon cell, over a tool that refused every polygon

`command-effects.tsv:115`, identical on both specimens:

    undo=1>8; img.roi=0:32,32,16,16>2:48,48,24,24:a240facb

`RoiScaler.scale` has been in this tree since [#377](https://github.com/aseeber/PyFiji/issues/377),
which needed the static for `Overlay.scale`. What #314 added is the twenty-three lines of
`run` and `showDialog` around it — and a way to check the cell's last eight characters.

**`command_survey.roi_string` refused a non-rectangular Roi outright until this ticket**, on
a stated ground that had gone false:

> the mask arm is not transcribed … PyFiji's `Roi` has no mask at all (`roi.py` is bounds
> plus appearance). The precondition's selection is a rectangle, which is the only kind any
> measured row's `img.roi` shows

Both halves were wrong. `ij1/polygon_filler.py` is `ij.process.PolygonFiller`, which is
exactly what `PolygonRoi.getMask()` runs (`PolygonRoi.java:1236-1251`), and this row's own
cell is a polygon. Scan-converting the scaled outline relative to its own bounds and taking
the reference's own four-byte SHA-256 gives `a240facb`, to the character. So the widening
went into the shared derivation and this row's whole `img.roi` term is compared rather than
its box alone.

That is the second finding and it generalises past this row: **114 committed cells carry an
`img.roi` and the tool that reads them could only answer the rectangles.** It can now answer
the polygon family as well; `OVAL` still raises, because `ij1/oval_mask.py` exists and no
measured cell checks it.

### Two undos, four lines apart, and only one of them is `Undo`

`run:35` is `Undo.setup(Undo.ROI, imp)` and `run:38` is `Roi.setPreviousRoi(roi)`. The first
arms `Edit ▸ Undo`; the second arms `Edit ▸ Selection ▸ Restore Selection`, which reads it
through a third class (`ImagePlus.restoreRoi:2261-2283`). `ij1/undo.py` has warned since #33
that the two are *"easy to conflate"*, and this row is where a reader meets both in one
method. The committed cell can only see the first, because `previousRoi` is a static no
observable term reads — so `roi.previous_roi` is written here and asserted in the test file
rather than against the reference.

### The clone that is not the one doing the work

`run:36` clones the selection and hands the clone to `setPreviousRoi`, which clones it again
(`Roi.java:2704`). One of the two copies is redundant. It is transcribed as written because
`RoiEnlarger.run:38` — one row away in the same submenu — hands over the **live** selection
and depends on the second clone entirely.

---

## 3. `Specify...` — a silent cell over a row that does real work

`command-effects.tsv:120` is `OK` in 6 ms and 5 ms with `-` in every observable column on
both specimens. `command_survey --pane tier` calls that `silent`, and the generated ticket
body called it *"the one column saying this ticket may be cheaper than its row count
suggests"*.

It is not cheap. The row runs end to end and installs a **new** selection:

* `run:50-57` seeds four statics from `imp.getRoi().getBounds()` — 16, 16, 32, 32;
* `showDialog` builds nine widgets and registers the plugin as its own `DialogListener`;
* `GenericDialog.showDialog` disposes without showing under macro options
  (`GenericDialog.java:1509-1511`), `dispose` calls `finalizeRecording` (`:1948`), and that
  calls the first listener once with a `null` event (`:1577-1580`);
* the listener reads the four numbers back and `drawRoi:147` builds `new Roi(32,32,16,16)`
  and sets it.

A different object, the same four integers, the same type — and `img.roi=0:32,32,16,16` is
what the observable prints either way.

**So the cell cannot tell this row from a row that returned at its first statement**, and
that is the third finding. The evidence for the transcription is the *absence* of every
other term, and each absence is a fact about the class:

| term | why it does not move |
| --- | --- |
| `undo` | `SpecifyROI` has no `Undo.setup` and no `setPreviousRoi` — the only one of the four that changes a selection and arms nothing to reverse it (`Straightener` makes neither call either and moves no selection) |
| `slice` | `:218-219` sets the slice it read |
| `prefs` | the four fields are class statics; nothing writes a file |
| `img.roi` | `drawRoi` rebuilds the selection the dialog's defaults came from |

`tests/test_selection_rows.py` §3 is built round that: it asserts the new selection **is
not** the old object, that the statics hold the dialog's answers afterwards, and that the
undo slot is still where the precondition left it.

### The four checkboxes are statics and the macro arm forces all four false

`oval`, `square`, `centered` and `scaledUnits` are `private static boolean` (`:31-34`), and
`getNextBoolean` under macro options answers `isMatch(options, key+" ")` — false unless the
key is present (`the-macro-fork.md` §3). `oval` is the one that can disagree with a click:
`run:52` sets it from an existing oval selection, so **a user with an oval selection gets
*Oval* ticked and the reference could not have.** That is
[#189](https://github.com/aseeber/PyFiji/issues/189)'s shape — a checkbox whose value goes
into a static outlives its own row — with the mitigation that all four statics are read only
by this class, so the exposure is this row's next invocation and not the walk.

### Two divisions on adjacent lines and only one is integer

`run:69-72`, the no-selection arm:

    width = imp.getWidth()/2;      // int / int   -> integer division
    xRoi  = width/2;               // double / int -> double division

`width` is a `double` static assigned from an `int` expression, so Java evaluates
`getWidth()/2` in integer arithmetic and widens afterwards. A 65-wide image gets a default
width of 32 and an x of 16.0, where reading all four lines as float arithmetic gives 32.5
and 16.25. Unreachable from the reference — whose specimens are even and whose precondition
always has a selection — so it is asserted directly.

### The live half of the listener refuses, and the reason is not this class's

`dialogItemChanged:171-206` has four branches, each comparing `e.getSource()` against a
widget. **PyFiji makes no dialog event at all**: `generic_dialog.notify_listeners` is
transcribed and has no caller in `ui/`, so the only listener call in this tree is
`finalize_recording`'s, with `None`. The branches raise by name at the first test rather
than being written as dead code. `ij1/roi_defaults_dialog.py` reached the same conclusion
from the other side in #302 and this is the second row to depend on it.

---

## 4. `Straighten...` — 260 lines, and the click reaches 17 of them

`command-effects.tsv:121` is `THREW` on both specimens:

    log=Straightener: Line, or rotated rectangle, selection required \n
    threw=java.lang.RuntimeException: Macro canceled

ADR 0014's precondition sets a **rectangle**; `isLine()` is `type>=LINE && type<=ANGLE`
(`Roi.java:2311`) and a rectangle is type 0. The `threw` is `IJ.error`'s own `Macro.abort()`
(`IJ.java:852`) and not a failure of the row — a reader who took the `return` at `:18` for
the exit would be looking for a throw that never happened.

That makes this the **third** row of this submenu whose cell is an error string, beside
`Fit Spline` and `Line to Area`; the other two are `ij.plugin.Selection`'s. It is #365's and
#335's recurring finding once more: a class's line count prices nothing, because the
specimen set decides which arm a click reaches.

### The rotated-rectangle disjunct is false rather than untaken

`:15` is `roi instanceof RotatedRectRoi`, and PyFiji has no such class — ADR 0007 §6 draws
the rectangle and nothing else. It is not a gap this row has to name: `roi_decoder` refuses
subtype 5 on the way in, `roi_encoder` refuses it on the way out, and no PyFiji gesture
makes one. So the disjunct is the constant `False` with a citation, which is the reading
`ij1/profiler.py:263` and `ij1/duplicator.py:713` already took of the same `instanceof` in
two other classes. **Three rows, one absent class, one answer** — and the arm it guards is
`IJ.run(imp, "Duplicate...", " ")`, which lands in the `straightenRotatedRect` refusal
`ij1/duplicator.py` has carried since #377.

### The first absence below the guard

`imp.lock()` and `WindowManager.getUniqueName` are both built. The first thing that is not
is `ij.gui.PolygonRoi` **as a class**: `straightenLine:136-152` constructs one from a
`FloatPolygon` and then calls `getState`, `exitConstructingMode`, `isSplineFit`,
`removeSplineFit`, `getNCoordinates`, `getLength` and `fitSplineForStraightening` on it —
seven methods of a subclass ADR 0007 replaced with a `type` field, the last a cubic spline
resample with no counterpart in this tree. It is named at the arm and not in `MENU_GAPS`,
because the row is built and a name in the mechanism vocabulary with no refused row behind
it is dead vocabulary.

---

## 5. `Enlarge...` — the arithmetic checks out and the dialog does not

`command-effects.tsv:118`, identical on both specimens:

    prefs=96:8c932e80>98:cc51960d(+.enlarger.distance=15.0,+.enlarger.pixels=false)
    img.roi=0:32,32,16,16>0:17,17,46,46

Type 0 in, type 0 out. `enlargeRectOrOval` (`:173-188`) is the whole of what ran and it is
eight lines of integer arithmetic on a rectangle: `x -= 15`, `y -= 15`, `width += 30`,
`height += 30`. Every other route through the class builds a `ByteProcessor` and runs a
distance map over it, and the reference never went near one.

`roi_enlarger.enlarge255` reproduces `0:17,17,46,46` exactly, through `roi_string`, in
`tests/test_selection_rows.py` §5. **The row still cannot be clicked**, and the reason is
three statements into its dialog.

### `GenericDialog.addToSameRow` — the thirty-second mechanism name

`showDialog:69` puts the units label *beside* the *Enlarge by* field. `addToSameRow` is two
booleans in ij1 (`GenericDialog.java:1095-1098`) and fifteen readers, and what they decide
is geometry:

| | `addToSameRow` false | `addToSameRow` true |
| --- | --- | --- |
| `gridx` | `0`, and `gridy++` | `RELATIVE`, same row |
| insets | recomputed per kind | left as the previous row's (`:797-799`) |
| label insets | per kind | `left = 10`, then back to 0 (`:163`, `:176`) |
| button row | `gridwidth = 2` | `gridwidth = REMAINDER` (`:1551`) |

`ij1/generic_dialog.py` has listed the flag among its absences since #37; what changed with
#314 is that a **row** reached it, which is `MECHANISM_NAMES`' own rule for when a name may
be declared. `add_to_same_row` is now a method with a raise in it rather than an absent
name, so a click is told why instead of getting an `AttributeError` out of the registry.

**A no-op stub would have been the wrong answer and that is the argument for the refusal.**
The flags decide placement, not behaviour, so ignoring them lays *Enlarge Selection* out
with the units label on its own row and the button row two columns wide — and nothing in
this repository could say the picture was wrong. `awt-peer-metrics.tsv` sizes components and
`arrange_grid` places them, and **no dialog this repository has measured puts two components
on one row.** That is a derivation rather than an impression, and it is two greps:
`docs/wayfinder/dialogpos-shown.tsv` holds the five dialogs whose frames were driven and
measured — `ZProjection`, `Import Image Sequence`, `Set Measurements`, `Resize Stack Canvas`
and `Scale` (which is `ij.plugin.Scaler`'s, not `RoiScaler`'s `Scale Selection`) — and
`grep -rn "addToSameRow()" ij/` over the pinned tree names six files, none of which backs
any of the five. A layout nothing has seen still draws, which is exactly the false green ADR
0012 forbids. `arrange_grid`'s own column-growth refusal is the precedent: an unmeasured
layout is refused by name, not invented.

It is the second name in that vocabulary about *where a widget goes* rather than about a
widget, beside `GridBagLayout's column-growth pass` — and the one of that pair whose
`mechanism_reach.SITES` node is a real ij1 method, since the growth pass has to borrow
`GenericDialog.addCheckbox` because `java.awt.GridBagLayout` is not in ij1's class graph at
all. Ten call sites in the pinned tree outside `GenericDialog` itself, over six files, and
exactly one of them is in a class that backs a row.

### Two preference keys, and a timing no other key in the registry has

`prefs.ENLARGER_DISTANCE` and `prefs.ENLARGER_PIXELS` are the cell's `+.enlarger.distance`
and `+.enlarger.pixels`: 96 keys in the team's file before the click and 98 after, so
neither existed and both defaults are the values in force.

They are read by **instance** field initialisers (`RoiEnlarger.java:16-17`), which is the
only such timing in `prefs.REGISTRY`'s neighbourhood. A `RoiEnlarger` is constructed per
click, so an edit to `IJ_Prefs.txt` reaches this row on the next click where a `CLASS_LOAD`
key needs a JVM restart. **`ij.plugin.RoiScaler` one row away is the exact opposite** — its
two defaults are `private static double`, so they survive the session and ignore the file
entirely. Two adjacent rows of one submenu, two opposite answers about where a dialog's
memory lives, and neither is derivable from the other.

`run:33-34` writes the keys **before** `:39` assigns the value it just used — and what
`Prefs.set` stores is the dialog's number, because `showDialog:92` has already overwritten
`defaultDistance`. Two writes of one field either side of the save.

### What every other route needs

The four distance-map arms — `enlarge`'s and `enlarge255`'s polygon routes and both
`shrink` helpers — all open with `ip.invert()` (`:151`, `:227`) or
`ip.setColor(255)`/`ip.fill(roi)` (`:196-197`, `:257-258`). `image_processor.process_table`
refuses `INVERT` by name as one of the three of ij1's sixteen ops with no caller here, and
`ip.fill(Roi)` reaches `ij.gui.Roi.getMask` through `ImageProcessor.setRoi(Roi)`
(`ImageProcessor.java:1747-1751`), which ADR 0007's dataclass `Roi` does not have. Below
them sit a processor-level threshold and `ij.plugin.filter.ThresholdToSelection` — wanted
twice on each enlarge route — neither of which any route reaches first.

---

## 6. What this ticket left standing

* **`ij.gui.OvalRoi.getMask`.** `roi_string` now answers the polygon family and still raises
  for an oval. `ij1/oval_mask.py` exists, so the transcription is available; what is missing
  is a measured cell with an oval `img.roi` in it to check against, and inventing one would
  be a digest nobody took.
* **The nine other `addToSameRow` call sites.** `ij.gui.RoiProperties` is the one of them a
  backlog row already waits on (`Image ▸ Overlay ▸ Overlay Options...`, #288), so the day
  the flag lands it is worth re-reading that row's refusal rather than assuming it is
  unaffected.
* **`SpecifyROI`'s `bAbort` field** (`:38`) is declared and never read or written anywhere
  in the class. Transcribed as a field so the list matches, and named here so the next
  reader does not go looking for the abort path it implies.
* **`ij1/__init__.py`'s prose census has no entry for any of this ticket's three new
  modules**, which is the eleventh landing in a row to say so.
  [#351](https://github.com/aseeber/PyFiji/issues/351) ruled that adding a line per ticket
  hides the lapse; it wants its own ticket.
