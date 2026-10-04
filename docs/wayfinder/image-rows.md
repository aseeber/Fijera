# `Image`'s last two invariant rows — two classes that stop at two widgets nobody had to invent

[#319](https://github.com/aseeber/PyFiji/issues/319). `Image ▸ Properties...` and
`Image ▸ Show Info...`, the two rows `command_survey --pane tickets` files under
`Image @ invariant`. Both are hard-coded menu items rather than `IJ_Props.txt` rows
(`Menus.java:173-174`), which is the shape `ij1/scale_dialog.py` already has one menu over.

**No Fiji was launched, no `jjs` was run and no reference was taken**: every figure below comes
off `docs/wayfinder/command-effects.tsv`, the pinned 1.54p tree under `build/ij1src/`, and this
package's own source.

The modules are `src/pyfiji/ij1/image_properties.py` and `src/pyfiji/ij1/image_info.py`; the
three `Calibration` methods they needed are in `src/pyfiji/ij1/calibration.py`; the evidence is
`tests/test_image_rows.py`.

|  | before | after |
| --- | --- | --- |
| rows of this ticket that are answered | 0 of 2 | **2 of 2** — 0 run, 2 `NeedsMechanism` |
| new mechanism names | — | **0** |
| purpose-built references taken | — | **0** |
| committed cells asserted | 0 | **4** — two rows × two specimens |
| backlog rows | 228 | **228** |
| rows still somebody's to build | 130 | **128** |
| tickets | 80 | **80** — the ticket's rows are discharged and stay in the backlog as `NeedsMechanism`, which is `destination_check.DISCHARGED_IN_PLACE` |
| mechanism queue, labels | 96 | **98**; `a non-image top-level window` 25 → **26**, `GenericDialog.addToSameRow` 1 → **2** |
| `command_survey.MECHANISM_NAMES` | 35 | **35** |
| `port_barrier` | 189 / 220 / 62 | **191 / 224 / 64** |

## 1. Scope: two rows, two classes, one submenu, and no props key between them

`Menus.java:167-186` builds the `Image` menu by hand, one `addPlugInItem` call per row, where
most of ij1 reads `IJ_Props.txt`. The two rows this ticket owns are `:173` and `:174`:

| row | class | interface | accelerator |
| --- | --- | --- | --- |
| `Image ▸ Show Info...` | `ij.plugin.ImageInfo` | `PlugIn` | `I` |
| `Image ▸ Properties...` | `ij.plugin.filter.ImageProperties` | `PlugInFilter` | shift-`P` |

So `Image @ invariant` is a **submenu × tier** ticket rather than a class ticket, and that is
ADR 0014's unit doing exactly what it is for: two unrelated classes that share nothing but a
menu and a measurement tier. Nothing here is a class split across two tickets.

`Show Info...` is also one of the eleven entries of `frame_commands.DEFAULT_COMMANDS`, so the
label is *drawn* twice and *owned* once. `command_survey`'s `<popup>` prefix handles the
duplicate and `executer._claim` enforces the single owner.

`Properties...` is a third spelling of a label this menu bar carries three times — the other
two are `Edit ▸ Selection ▸ Properties...` and `<roipopup> ▸ ROI Properties...`, both backed by
`ij.plugin.Selection` and both **still `NotBuilt`**. They belong to
[#293](https://github.com/aseeber/PyFiji/issues/293) and this ticket did not move them;
`docs/wayfinder/command-effects.tsv:114` is their cell and `tools/command_survey.py`'s
`classify_row` keys on the path rather than on the bare label, which is what keeps one module
claiming `"Properties..."` from discharging three rows.

## 2. The two cells, and what each one can be asked

`docs/wayfinder/command-effects.tsv`, invariant tier, one arm of `the-macro-fork.md`'s two:

| row | outcome | ms (a / b) | after | line |
| --- | --- | --- | --- | --- |
| `Show Info...` | OK / OK | 45 / 46 | `wins=Results|Info for s.tif` | `:164` |
| `Properties...` | OK / OK | 11 / 8 | `-` | `:165` |

**`Properties...` is `--pane tier`'s `silent` predicate and it is not an early return.** The
trace is in `ij1/image_properties.py`'s docstring and `apply_properties` is the whole of it; a
click that accepts every default sets the dimensions the image already has, rewrites the three
pixel dimensions with the same numbers, splits `"0 sec"` back into a zero interval, splits
`"0,0,0"` back into three zero origins, and finds `cal.equals(calOrig)` true. Run on both
reference specimens in
`tests/test_image_rows.py::test_the_invariant_arm_is_a_fixed_point_on_both_reference_specimens`,
which is the only assertion in this ticket that stands where a measured behaviour would.

**Both of this dialog's checkboxes are the macro fork's blind spot, and on these two specimens
both arms agree.** `the-macro-fork.md` §3 is the general form: `getNextBoolean` under macro
options throws the widget's state away and answers `isMatch(options, key+" ")`, false for every
key of `path=<tmp>/o.tif`. Here the seeds are `cal.getInvertY()` and
`imp.getGlobalCalibration()!=null`, and on an uncalibrated specimen in a runtime with no global
calibration both are false too. That is a claim about *these specimens* and not about the row —
a calibrated image with *Invert Y coordinates* already ticked would have a cell that proves
less.

**`Show Info...`'s cell records a window and not a character of its text.** `after` is the
window list and `obs` is the same list with the Results window promoted. So the whole of what
the reference saw is one text window titled for the specimen, which is what ADR 0018 §2's axis
files the row under — and it is why §4 below has to say out loud that the size rule is read off
the source rather than measured.

## 3. `ImageProperties` is `ScaleDialog` one widget earlier, and the pair is the finding

`showDialog` makes nineteen calls on its `GenericDialog`. The first six land and the seventh
raises:

    :66-68   addNumericField("Channels (c):" / "Slices (z):" / "Frames (t):", n, 0)
    :69      setInsets(0, 5, 0)
    :70      addMessage("Note: c*z*t must equal N", null, Color.darkGray)
    :71      setInsets(15, 0, 0)
    :75      addNumericField("Pixel_width:", cal.pixelWidth, digits, 9, null)
    :76      addToSameRow()                                            <-- the refusal

`generic_dialog.GenericDialog.add_to_same_row` is the raiser, and `MENU_GAPS` carries that
method's own `SAME_ROW_ABSENT` constant rather than a second spelling of it —
`ij1/roi_enlarger.py:423` is the other row on this mechanism and takes it the same way. The
module makes the call ij1 makes rather than hand-placing a raise, which is the only arrangement
in which the row and the widget cannot drift apart.

Set beside its neighbour:

| | dialog calls | stops on | what is missing |
| --- | --- | --- | --- |
| `ScaleDialog` (`Analyze ▸ Set Scale...`) | 7 | the 5th, `addPanel` | a component `arrange_grid` has no cell kind for |
| `ImageProperties` (`Image ▸ Properties...`) | 19 | the 7th, `addToSameRow` | two booleans fifteen `add*` methods branch on |

Both are `ij.plugin.filter`, both write a `Calibration` out of a `GenericDialog`, both close
with the same four statements — `setGlobalCalibration`, a repaint fork,
`FileOpener.setShowConflictMessage`, a `Recorder` block — and **neither can draw**. A reading
that filed both under *"the dialog is unbuilt"* would have missed that PyFiji builds every
widget `ImageProperties` asks for and still cannot place them.

**The message at `:70` is one line, which is why this row is not a second
`ij.gui.MultiLineLabel`.** `addMessage` builds a `MultiLineLabel` only for text containing a
newline (`GenericDialog.java:794-795`), and
[#356](https://github.com/aseeber/PyFiji/issues/356)'s `Compiler...` refuses there on a
four-line `info`. `"Note: c*z*t must equal "+stackSize` has none, so this dialog walks past the
mechanism its neighbour stops on and stops on the next one — which is the third distinct
`GenericDialog` mechanism in three tickets and the reason `MECHANISM_NAMES` is named for
methods rather than for the class.

### The correction this ticket owed one menu over

`ij1/scale_dialog.py`'s `run` carried a call-graph argument for treating `global1` as the
constant `False`, and half of it said `Image ▸ Properties...` *"has no module in this package at
all"*. That half is now false and the conclusion is not: the new module refuses too, one widget
**earlier**. The sentence is corrected in place with the correction written down, because a
reader who found `ij1/image_properties.py` and not the correction would have had no way to tell
which half had moved. Three writers can make ij1's `globalCalibration` non-null
(`ScaleDialog:113`, `Calibrator:199`, `ImageProperties:197`) and PyFiji builds none of them;
`tests/test_image_rows.py::test_the_global_read_is_the_constant_false_and_the_call_graph_says_why`
derives that trio off the pinned tree rather than off either module's prose.

## 4. `ImageInfo` is filed under its window, and the census is what makes that honest

ADR 0018 §2's axis is what a row **waits on**, and the cell says one window. So `Show Info...`
joins `a non-image top-level window`, the queue's largest entry, as its 26th label and its third
under `ij.text.TextWindow` (`tests/test_plug_in_frame.py`'s `WINDOW_CLASSES`).

**Paying the window does not make this row faithful, and the sentence says so out loud.**
`ij1/thread_lister.py` is the precedent for a refusal that states that property rather than
leaving the queue's standing promise to be read as one. What is different here is that the
shortfall above the window is **countable**: `image_info.ABSENT_ABOVE_THE_WINDOW` is eight
collaborators of `getInfo` that this package has not got, five of them made permanent by a named
ruling rather than merely unwritten.

| absent | `ImageInfo.java` | ruling |
| --- | --- | --- |
| `IJ.getInstance` | `:37`, `:127` | ADR 0002 |
| `ImagePlus.getPropsInfo` | `:393` | — |
| `Overlay.size` / `.isSelectable` | `:401`, `:403` | ADR 0007 §6 |
| `Roi.getTypeAsString` | `:445` | — |
| `RotatedRectRoi`, `EllipseRoi`, `PointRoi`, `ij.gui.Line` | `:418`, `:430`, `:447`, `:459` | ADR 0007 |
| `GUI.getScreenBounds` | `:378` | `ij1/gui.py:71` |
| `Interpreter.getInstance` | `:409` | — |
| `Exif_Reader` | `:106` | `docs/wayfinder/the-scope-floor.md` |

The table is graded from **both** ends, which is the whole reason it is a table and not a
sentence. Each `(line, token)` pair is checked against the pinned tree, so a citation cannot
rot; and each name is checked to still be an absence in `src/pyfiji`, so the census cannot
outlive the shortfall it claims.

**The second half earned its keep on the commit that added it.** This document and the module
said *nine* until the probe ran: `CompositeImage.getModeAsString` is **built**, at
`ij1/composite_image.py:391`, and had been since #57's neighbourhood. A census of absences with
no oracle would have shipped that claim inside a live refusal sentence, where
`command_survey --check` grades the mechanism name and nothing at all grades the count beside
it. That is the same failure mode `CLAUDE.md`'s running-total sentence has spent most of its
history in, one level down.

### What is transcribed below the refusal, and why it is these five

`d2s`, `get_lut_info`, `get_display_ranges`, `get_image_properties` and `window_size` — the
parts of this class that are pure, complete and gradeable. `getInfo` itself (`:125-484`) is
**not**: it is 360 lines whose value is the order and the exact spacing of forty-odd output
lines, and eight of its collaborators are absent, so a transcription would raise in eight places
on the reference specimen and assert nothing about the one thing it is for.

Four readings out of the five, each asserted:

- **`d2s` is the class's own private static and not `IJ.d2s`** (`:532-534`). `IJ.d2s(n)` is two
  decimals for everything; this asks the number. So a calibrated stack's `Voxel size:` line reads
  `0.1625x0.1625x1` and not `0.16x0.16x1.00`. Fourteen of `getInfo`'s lines take this one and six
  take `IJ.d2s` with an explicit count.
- **`getDisplayRanges` caps at seven channels silently** (`:503`). An eight-channel composite
  prints seven ranges and no note that one is missing — the one place in the whole text where the
  output is not a function of the input.
- **`getImageProperties` has two nulls and the caller can tell them apart from neither**
  (`:539-540`, `:553`): no properties at all, and every property skipped. `getImageInfo:77` tests
  the result once.
- **`run:26`'s separator test is four hyphens where the separator is forty-four** (`:86`). Any
  property value holding `"----"` sends the row down the 450×600 arm with no metadata block
  present at all. And the three sizes do not order the way `run`'s two lines suggest: the wide
  arm is 600 tall and the *tall* arm is 630, so an image with a selection and no metadata gets a
  taller window than one with both.

The size rule is read off the source. `command-effects.tsv` has no geometry column, so the cell
does not contradict it and cannot confirm it; said plainly rather than worded as if it could.

## 5. Six locals are computed and never read, and three of them read the wrong fields

`ImageProperties` is 358 lines and six of its locals are dead.

- **`project`** (`:60-64`) — the `CompositeProjection` property, normalised across five
  statements to one of `Min`, `Max`, `Sum`. Nothing below reads it. Transcribed as
  `composite_projection` anyway (`thread_lister.WINDOW_TITLE`'s rule: a reader finding it absent
  could not tell a reading from an oversight), because the normalisation has a finding in it —
  **the three tests chain on the local they have just overwritten**, so the `Max` test at `:63`
  reads `"Min"` rather than the property whenever the `Min` test fired, and a value holding both
  words answers `Min`. Reading the four statements as four independent tests gets that exactly
  backwards.
- **`reset`** (`:139`) — declared `false`, never assigned, never tested. Its name survives twenty
  lines down as the comment `// reset` at `:160`, above the branch it was named for, which asks
  the fields directly.
- **`channels`, `depth`, `frames`** (`:298-300`) — `textValueChanged`'s first three statements,
  none of them read afterwards, and **all three indices off by one against their names**:
  `elementAt(2)` is *Frames (t):*, `elementAt(3)` is *Pixel_width:* and `elementAt(4)` is
  *Pixel_height:*, because `showDialog` itself takes the width/height/depth trio from `3`, `4`
  and `5` (`:101-103`).
- **`PIXEL`** (`:17`) — not a local but the same class of thing: a declared unit index no arm of
  `getUnitIndex` can return. An unscaled image's unit is `"pixel"`, which matches nothing above
  `OTHER_UNIT` and comes back as 10. So the one unit every uncalibrated image in ImageJ has is
  the one this class's own table cannot name.

All six are asserted off `ImageProperties.java` rather than off this prose
(`tests/test_image_rows.py::test_the_five_dead_locals_are_really_dead_in_the_pinned_source`, and
the `pending` tuple's `OTHER_UNIT` for the sixth), because a claim that ij1 computes something
and never reads it is exactly the kind that goes stale when a release moves.

## 6. Six smaller readings, all asserted

- **`Calibration.equals` compares five fields of twenty and it does not matter** (`:475-486`).
  The three `calOrig` callers all mutate the image's live calibration *before* asking, so the
  test decides whether `setCalibration` replaces the object with a copy of itself — not whether
  the image keeps the change. The origins, the frame interval, the time unit and the Y and Z
  units take effect either way. There is a fourth caller and it asks a different question:
  `FFTMath.java:154` compares **two different images**, which is the one site where the short
  field list is the whole of the answer.
- **`fps` is set and never cleared** (`:177-178`). A 0.5 s interval writes 2 fps; a later OK with
  a 10 s interval leaves that 2 in place. Visible in the *other* row of this ticket, where a
  non-zero `fps` displaces the frame-interval line entirely (`ImageInfo.java:263-269`) — the one
  place the two classes touch.
- **Three of `getUnitsPerCm`'s nine conversions are rounded decimals** (`:287-289`): an inch is
  `0.3937` where `1/2.54` is `0.39370078…`, a foot `0.0328083`, a mile `0.000006213`. So an
  inch-to-micron rescale in this dialog is right to five figures and no more, and that is ij1's
  arithmetic rather than a transcription loss.
- **`getUnitIndex`'s `"u"` arm catches more than microns** (`:263`). Anything starting with the
  micro sign, `"u"` or `"micro"` answers `MICROMETER`, so a calibration whose unit is `"units"`
  rescales as if it were microns. And `"metre"` is `OTHER_UNIT` while `"meters"` is `METER`,
  because the test at `:267` is `startsWith("meter")`.
- **A missing Y origin copies the X one and a missing Z origin does not** (`:190-191`), so an
  *Origin (pixels):* field holding one number sets two coordinates. There are three ways to reset
  a calibration and one of them is a number (`:159`): an empty unit, the word `none` in any case,
  or a pixel *width* of zero — and the reset writes all three dimensions, so clearing the width
  field loses the height and depth too.
- **`validateInterval`'s two bounds are both exclusions** (`:236`). `firstLetter>0` declines a
  string that is all unit and `firstLetter<length-1` declines a trailing single letter, so the
  repair runs only for a number followed by two or more letters — and the two strings it declines
  are the two a user is most likely to get wrong. The micro sign is a letter to Java's
  `Character.isLetter` and to Python's `str.isalpha` alike (U+00B5 is category `Ll`), so
  `"0.04µsec"` *is* repaired.

## 7. Work left

- **`ij.text.TextWindow` is now 3 of the 26 labels on the queue's largest entry**, and #319's
  census is the first evidence that that group is not uniform: `thread_lister` and
  `text_file_reader` are finished above their window and `Show Info...` is eight names short of
  it. Whoever builds the window frees three labels and answers one and a half rows.
- **`GenericDialog.addToSameRow` now has two rows on it** (`Edit ▸ Selection ▸ Enlarge...` and
  this one), which is the first time that name has had more than one. Both are geometry and
  neither needs any new widget — `roi_enlarger`'s note is the reading, and
  `docs/wayfinder/awt-peer-metrics.tsv` plus `arrange_grid` are what would have to grow a notion
  of two components in one row.
  **Paid by [#525](https://github.com/aseeber/PyFiji/issues/525), and the second half of that
  sentence is where it was wrong.** `awt-peer-metrics.tsv` did not have to grow at all: the
  components in a same-row are the ones it already measures, and what `arrange_grid` was
  missing was the *column count*, which it had been taking from a constant. Both rows run.
  See [`same-row.md`](same-row.md).
- **`ImagePlus.setGlobalCalibration` is named and not built** (`image_properties.GLOBAL_CALIBRATION_ABSENT`),
  and with it `WindowManager.repaintImageWindows` and `FileOpener.setShowConflictMessage`. All
  three sit behind the *Global* checkbox of both this row and `Set Scale...`, so whichever ticket
  takes the third writer (`ij.plugin.filter.Calibrator`, [#301](https://github.com/aseeber/PyFiji/issues/301)'s
  `Analyze ▸ Calibrate...`) decides it for all three at once.
- **`textValueChanged` has no delivery and the absence is not this class's.**
  `generic_dialog.notify_listeners` is transcribed and nothing in `ui/` calls it, so no PyFiji
  dialog delivers a text event to anything — `ij1/specify_roi.py:46`, `ij1/resizer.py:88` and
  `ij1/scale_dialog.py` carry the same finding. This is the fourth row to record it and the first
  whose listener rewrites *other* fields rather than a label.
- **Not done and named**: `ImageInfo.getInfo`'s 360 lines, `getExifData`'s reflection, the
  no-image `showInfo()` arm, and each of the eight absences in the census. None is stubbed.
- **`src/pyfiji/ij1/__init__.py`'s prose census is at 161 modules, 98 unnamed**, derived with the
  one-liner `docs/wayfinder/import-rows.md` records; `image_properties.py` and `image_info.py`
  are both among the 98, and #356's entry read 159 and 96.
  [#351](https://github.com/aseeber/PyFiji/issues/351) ruled that adding a line per ticket hides
  the lapse rather than fixing it, so the number here is the only thing that moves.
