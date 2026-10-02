# `Image > Color > Edit LUT...`, whose recorded click never draws a swatch

[1 unbuilt row backed by ij.plugin.LUT_Editor, in Image >
Color](https://github.com/aseeber/PyFiji/issues/371). One class at all tiers is ADR 0014's
ticket unit where the class **measures**, and this one does: `command-effects.tsv:175` is a
specimen-dependent cell, so the row owed a purpose-built reference and
`docs/wayfinder/lut-editor-reference.tsv` is it — **427 cells over 11 groups, and PyFiji
agrees with ij1 on every one.**

| row | class | verdict | what the dialog waits on |
|---|---|---|---|
| `Edit LUT...` | `ij.plugin.LUT_Editor` | **runs** | `GenericDialog.addPanel`, twice over |

The row is built and **a click on it in the application refuses**. Those are not in tension,
and §4 is the whole of why.

## 1. The measured arm is the one with no grid on it

`LUT_Editor.run` ends in a `GenericDialog` carrying a 192×192 panel of colour swatches and four
buttons. `command_effects.js` drives every row under macro options, and
`GenericDialog.showDialog` under macro options is

    if (macro) { dispose(); recorderOn = …; }        // GenericDialog.java:1509-1512

— dispose, return, nothing shown. `wasCanceled` is a plain field that only the Cancel button
writes, so `:62`'s test fails and `:66`'s `applyLUT()` runs. **Every cell of
`command-effects.tsv:175` is that arm**, at 7 ms on specimen a and 19 ms on specimen b, and the
class's 192-pixel product is on the other one.

This is `docs/agents/measuring.md`'s *"a harness that suppresses a prompt has answered it on the
user's behalf — ask which answer"* with an unusually clean answer: **OK**, because the field the
test reads is one no macro can set.

## 2. The committed cell is three fields and the row's own product is not one of them

`command-effects.tsv:175`'s after-side is `img.dmin`, `img.dmax`, `img.thr` — and
`command_effects.js`' `KEYS` (`:1157`) holds **`img.lut`** as well, sampled on both passes. It
is absent from `afterSide`'s union because it did not move, and that is the row's doing rather
than the harness's:

    IndexColorModel cm = new IndexColorModel(8, 256, reds2, greens2, blues2);   // :428
    ip.setColorModel(cm);                                                      // :430

`reds2`/`greens2`/`blues2` are the **same three arrays** `setup:127-129` read out of the image's
own colour model, aliased at `:416` when the map is 256 long. So `lutStr` digests identical
bytes before and after, and the reference records `post.lut == pre.lut` on all five specimens.
**A row whose entire purpose is to change a palette left no trace of a palette change**, because
nothing was edited on the arm that ran.

What the cell does record is a side effect two classes down. `ImageProcessor.setColorModel` ends

    minThreshold = NO_THRESHOLD;                     // ImageProcessor.java:196

so installing a palette *identical to the one already there* clears the threshold. Both
specimens carried one and both lost it. `image_processor.set_color_model`'s docstring has
carried that fifth statement since #372 — thirteen `Image ▸ Lookup Tables` cells are it — and
this is the first row where it is the **only** thing the measurement can see.

`test_the_palette_this_row_installs_is_the_one_it_replaced` asserts the equality rather than
leaving the absence to be read as an oversight. That is `docs/agents/measuring.md`'s rule about
`command_inventory.js`' separator filter, one table over: an absence in a committed asset is
exactly what a later reader takes for a measurement.

## 3. Two specimens, one sentence, two different statements

Both cells read `img.thr=…>none`, and the threshold does not go at the same place.

| | `:30`'s test | where the threshold went | display range |
|---|---|---|---|
| a, `64x64x17:8bit` | `bitDepth!=8` is false | `applyLUT` → `setColorModel:196` | `0..255`, unmoved |
| b, `96x64x16:16bit` | true | `:31`, before the panel exists | `60000..65535 → 61000..62294` |

`ShortProcessor.resetMinAndMax` is `findMinAndMax(); resetThreshold();` (`:282-286`), so
specimen b arrives at `:35` with its threshold already gone; specimen a still holds `51-199`
there, and the reference's `reset.thr` column is the two of them side by side. The distinction
is about the **guard** and not about the processor —
`ByteProcessor.resetMinAndMax` clears a threshold too, by the long route
(`setMinAndMax(0,255)` ends `minThreshold = NO_THRESHOLD`, `ByteProcessor.java:472`) — it is
simply never reached.

`61000..62294` is slice **one**'s data range and not the stack's: `findMinAndMax` walks one
processor's pixels, and specimen b's first slice is `61000 + ((x*5 + y*13) % 2000)` over 96×64,
where `x*5+y*13` tops out at 1294 and the modulo is the identity. Slice 2 holds a 65535 that
nothing looks at.

## 4. The grid and the colour picker behind it are one mechanism

`:59` is

    gd.addPanel(panel, GridBagConstraints.CENTER, new Insets(10, 0, 0, 0));

over a `Panel` holding the `ColorPanel` and a 4×1 `GridLayout` of four `Button`s.
`ij1/generic_dialog.py` has every field this dialog asks for — which is **none**, it has no
fields at all — and no way to put a component between them. `channel_arranger.PANEL_ABSENT` has
spelled `GenericDialog.addPanel` since [#335](https://github.com/aseeber/PyFiji/issues/335), and
[#340](https://github.com/aseeber/PyFiji/issues/340)'s `Process ▸ Batch ▸ Convert...` is the row
that put it into `command_survey.MECHANISM_NAMES` — a name there with no refused row behind it
is dead vocabulary and could not have been declared earlier.

The finding is the second caller. `mouseReleased:200-226` opens one or two
`ij.gui.ColorChooser`s, and `ColorChooser.getColor` is three `addSlider` calls and then

    gd.addPanel(panel, GridBagConstraints.CENTER, new Insets(10, 0, 0, 0));   // ColorChooser.java:45

— the same call, the same three arguments, one class over. So **the grid and the thing a click
on the grid opens wait on the same door**, and building `addPanel` costs this row once rather
than twice. `image-color-rows.md` §8 listed `addPanel` as wanted by `Arrange Channels...` and
said *"nothing else in the backlog asks for it today"*; that sentence is corrected in the same
commit, and what corrected it is a row that asks for it **twice**.

**The row is still built**, because `executer.is_built` asks what the *recorded* click does and
this one runs to `:69`. `channel_arranger.PANEL_ABSENT` is the precedent one row over — same
submenu, same mechanism, same ruling — and it states the rest of it: a sentence here is not a
`MENU_GAPS` entry and therefore not a `MECHANISM_NAMES` name, because a name in the queue with
no refused row behind it goes red on `test_no_declared_mechanism_is_dead_vocabulary`.

### 4.1 The refusal is placed where the widget would be built, not where ij1 calls `addPanel`

ij1 calls `addPanel` unconditionally and finds out at `:60` whether anything will be shown;
under macro options the call succeeds and the component is disposed unpainted. So the faithful
statement is not *"`:59` raises"* — it is that **PyFiji cannot build the widget `:59` adds, and
under macro options nobody builds a widget at all.** `run` therefore tests `gd.macro`
(`Macro.getOptions()!=null`, latched at `GenericDialog.java:120-121`) and raises only on the arm
where something would go on screen. A transcription that raised at `:59` regardless would refuse
the very cell this module reproduces, and would have been green on every ratchet while doing it.

## 5. `newSize<mapSize` is replication whatever `Scale Using:` says

`scale:326-333` is a three-way dispatch whose first test makes two of the three choices one-way:

    if (newSize==mapSize) return;
    else if (newSize<mapSize || scaleMethod.equals(choices[0]))  scaleUsingReplication(…)
    else if (scaleMethod.equals(choices[1]))                     scaleUsingInterpolation(…)
    else                                                         scaleUsingSplineFitting(…)

So `Interpolation` and `Spline Fitting` only ever **grow** a map. The reference records each
method called by name *and* the same pair through `scale`, which is what turns that into a
measurement: `scale/Interpolation/256->128` has its own digest for the direct call and the
**replication** digest for the dispatch.

That matters because the choice is a `static` (`:106`), so `Set...` on one image decides the
default for the next image and the one after — and a user who picked Spline Fitting and then
shrank a map gets replication with no indication that anything was ignored.

## 6. The spline arm divides by zero, and only §5's first test keeps it unreachable

`scaleUsingSplineFitting` builds its knots as

    xValues[i] = (int)(i*(double)newSize/(mapSize-1));           // :389

and `ij.measure.SplineFitter.evalSpline` divides by `x[rs]-x[ls]` (`:188`, `:195`) without
checking that the knots are distinct — the javadoc asks for it (`SplineFitter.java:6`) and no
constructor enforces it. When `newSize < mapSize` the ratio is below one and the knots collide;
`0.0/0.0` is `NaN`, `Math.round(NaN)` is `0`, and **the whole palette comes back black**. The
reference measures it in all three channels at `256->128` and `256->64`.

Nothing can reach it, and the reason is exactly one line: `scale:328` sends every shrink to
replication. It is measured anyway, because a method that no caller reaches is still a method
and an arm nobody has looked at is how the next reader concludes the transcription was complete.

The consequence for the port is a named divergence rather than a matching crash:
Python raises `ZeroDivisionError` where Java returns `NaN`, so `spline_fitter._jdiv` is four
lines of Java's own division semantics. Without it the port would raise where ij1 answers, which
is a *different* wrong answer and one that looks like a bug in the port.

`ij1/spline_fitter.py` transcribes one constructor of three. The `float[]` pair is the same
twenty lines with the element type swapped — `test_the_float_door_of_the_fitter_is_the_same_
arithmetic_at_a_different_type` asserts the two bodies are character-identical in the source —
and the periodic-continuation arm belongs to `ij.gui.PolygonRoi.fitSpline`, which
`ij1/roi_decoder.py:667` already refuses by name.

## 7. The ramp is single precision, and 427 agreeing cells could not tell

`colorRamp:157-160` declares `float difference` and `float rstep`, so the fill

    reds[index] = (byte)(start + (index-initialC)*rstep);        // :162

is evaluated at 32 bits and narrowed to a byte. **Every case in the reference agrees either
way** — a transcription at Python's double would have passed all 427 cells — so the claim is
one the table cannot support and a search was needed instead. The smallest witness is
`0 → 2 over 82 entries`, where entry 41 is `0.99999994` at single precision and exactly `1.0` at
double: one byte, one unit, one width. `test_the_ramp_is_computed_at_float_and_not_at_double`
spells that case, and it is the only thing in the tree that would notice.

The general shape is worth carrying: **a reference that agrees everywhere has not established
that the arithmetic is right, only that no case it holds separates the candidates.** Where the
source names a width, look for the separating case rather than reading the agreement as
evidence — and if none is reachable, say the width is unmeasured instead of implying it was
checked.

## 8. What the row cost, and the numbers it moved

* **The destination moves by one**, which is what `destination_check.py 371` asks: the row is
  neither `NotBuilt` nor `an unbuilt arm` any more.
* **The backlog moves by one**, 176 to 175 — `NotBuilt` 34 to 33 — because this row *runs*
  rather than naming a mechanism.
* **The mechanism queue moves by nothing**, and by no name. `PANEL_ABSENT` and
  `MESSAGE_ABSENT` are sentences inside a built module, which is `channel_arranger`'s rule and
  `channel_splitter.SPLIT_GREYS_ABSENT`'s before it.
  > `MESSAGE_ABSENT` is **gone** as of
  > [#509](https://github.com/aseeber/PyFiji/issues/509): the three guards it covered are
  > transcribed, because `IJ.showMessage` has an `ij==null` arm (`IJ.java:816-817`) that
  > `ij.gui.MessageDialog` has not. The point this bullet makes is unchanged and was the
  > reason the landing cost this row nothing — a sentence inside a built module is in no
  > queue, so there was no declaration to move. `PANEL_ABSENT` stands.
* **`tools/fiji_locks.py --census`' *neither* bucket moves by one**, 70 to 71, and
  `fiji-locks.md` §3's cell with it — the doc census caught the stale number on the first run.

## 9. What is not done

* **`GenericDialog.addPanel`**, which now has this row's two call sites on top of the seven
  modules that already name it — `batch_converter`, `batch_processor`, `calibrator`,
  `channel_arranger`, `convolver`, `image_properties` and `scale_dialog`. It is the one door
  in `ij.gui.GenericDialog` that takes a component the dialog did not make, and every other
  widget call of every one of those dialogs is already built. (Derived with
  `grep -rl addPanel src/pyfiji/ij1/` on the commit that landed this ticket, which is a hand
  count and will go stale; `command_survey --pane mechanism` is the figure that will not.)
* **`ij.gui.ColorChooser`**, which is 108 lines and would be one small module — except that its
  own `getColor` reaches `addPanel` at `:45`, so it cannot run until that does. §4 is why the
  two are one ticket and not two.
* **`ColorPanel.paint` (`:442-474`)**, the 256-swatch grid, in `java.awt.Graphics2D` — the
  mechanism `ij1/lut_viewer.py` refuses on one row over. Two of its three arms would be wrong
  on screen if it were built: `:459` measures the right-hand edge with
  `(y*entryWidth)+entryHeight` and `:468` the top edge with `(x*entryWidth), (y*entryWidth)` —
  `entryWidth` where the axis is `y`, invisible only because both constants are 12 (`:93`).
  `test_paint_measures_two_of_its_edges_on_the_wrong_axis` pins the reading against the source,
  so whoever builds the grid meets it before the pixels do.
* **`Recorder.suspendRecording`/`resumeRecording` (`:40`, `:61`)** — a per-thread suspend count
  `ij1/recorder.py:114` already names among its absences. There is nothing here to suspend,
  which is why the two calls have no observable rather than an approximated one; the day the
  Recorder is built, this row is one of the places that will need it, because the `Set...`
  dialog's two fields would otherwise be recorded as the row's own arguments.
* **`ImagePlus.getChannelProcessor` (`:120`, `:278`, `:429`)** — `ImagePlus.java:393-395` is
  `return getProcessor()` and `imp.color_model` is that, but `CompositeImage.java:123-128`
  returns `cip[currentChannel]` in COMPOSITE mode and ADR 0007 has no per-channel processor to
  be it. Confined to a COMPOSITE-mode composite, which neither ADR 0014 specimen is, and it is
  the same absence `composite-image.md` names from the blending side.
