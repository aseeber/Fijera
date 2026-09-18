# `Image ▸ Stacks ▸ Images to Stack`, the submenu's one invariant row

[#337](https://github.com/aseeber/PyFiji/issues/337). One row, one class, and a refusal whose
**missing half** is the evidence.

| row | class | measured arm | answer |
| --- | --- | --- | --- |
| `Images to Stack` | `ij.plugin.ImagesToStack` | `convertImagesToStack:71`, `IJ.error` | **runs** |

`src/pyfiji/ij1/images_to_stack.py` is the module; `tests/test_images_to_stack.py` is the
evidence. No Fiji was launched, no `jjs` was run and no purpose-built reference was taken — an
invariant row's evidence is already committed in `docs/wayfinder/command-effects.tsv`.

## 1. Two image windows are open and the row still says it needs two images

`docs/wayfinder/command-effects.tsv:182`, both specimens, 54 ms and 49 ms:

```
outcome=THREW   wins=Results>Results|Log
log=Images to Stack: At least two open 2D images required. \n
threw=java.lang.RuntimeException: Macro canceled
```

ADR 0014's precondition shows a blank `second` (16×16 8-bit) and *then* the specimen
(`tools/command_effects.js:2198-2203`), so `WindowManager.getIDList()` is length two on both
runs. The prose `wins=2` in the committed precondition string is those two windows. Reading
that as *two images to stack* is the mistake this row is built to make:

```java
for (int i=0; i<wList.length; i++) {                             ImagesToStack.java:60
    ImagePlus imp = WindowManager.getImage(wList[i]);                              :61
    if (imp.getStackSize()==1)                                                     :62
        images[count++] = imp;                                                     :63
    else
        stackCount++;                                                              :65
}
if (count<2) {                                                                     :67
```

The specimen is a **stack** — 17 slices on a, 16 on b — so `:62` is true once and false once,
`count` reaches 1, and `:67` is the arm both cells measured. The unit the guard counts is in
the class's own sentence: *2D images*, not windows.

This is the general shape rather than an incident of this row. `command-effects.tsv`'s
precondition column describes the **state** a click met, and a guard counts whatever the guard
counts; `wins=2` is a window census and `getStackSize()==1` is not. Any row whose class walks
`getIDList()` and filters it should be read against the filter, not against the census.

## 2. The sentence the cell does **not** carry says the other window was flat

`:67-73` builds its message in two pieces:

```java
String msg = "";                                                                   :68
if (stackCount>1)                                                                  :69
    msg = "\n \nUse the Image>Stacks>Tools>Concatenate\ncommand to combine stacks."; :70
IJ.error("Images to Stack", "At least two open 2D images required."+msg);          :71
return;                                                                            :72
```

and the committed log line is the first piece **with nothing after it**. So the cell does not
only say *fewer than two flat images*; it says *not more than one stack either*, which is
`stackCount==1`, which is the specimen and nothing else. A precondition that had opened two
stacks would have produced a strictly longer log line from the same `IJ.error` call.

`tests/test_images_to_stack.py` grades that from both sides: it drives the row on
`command_survey.precondition` and requires the suffix to be **absent**, then opens two stacks
of its own and requires the same refusal to carry it. An absence is only evidence when
something can produce its presence.

## 3. The log line is the harness's arm, and a click's arm is a dialog

`IJ.error(String,String)` logs only under `redirectErrorMessages` (`IJ.java:845-849`) and
otherwise calls `showMessage`. `tools/command_effects.js:2333` sets that flag per command, in
its own words *"makes IJ.error log instead of opening a modal MessageDialog"* — so every
`IJ.error` cell in `command-effects.tsv` is the redirected arm, and a user clicking the row in
Fiji gets a dialog.

PyFiji's `IJ.error` logs unconditionally, which is `ij1/ij.py`'s own ruling: *a dialog PyFiji
cannot yet draw must not become a silently swallowed error*. So the row is `MENU_ROWS` by
`gel_analyzer.py`'s rule that the declaration follows the arm the reference measured, and it
is the same reasoning that put `Montage to Stack...` on the built side one submenu over
(`docs/wayfinder/stacks-tools-rows.md` §1).

Two divergences ride on the line and neither is this class's, both already ruled in
`ij1/stack_maker.py`: PyFiji's log line carries its own marker where Fiji's carries none, and
`Macro canceled` is a thrown `RuntimeException` in Fiji and `macro.aborted()` here.

**One thing is this class's own.** `IJ.error` is called with *two* arguments here, so
`title2` is `"Images to Stack"` rather than the app name `imagej-legacy` patches into the
one-argument overload — which is why this log line is the one in the group where Fiji's text
and ij1's source agree word for word, and why `stack_maker`'s does not.

## 4. Behind the refusal is a dialog the dismisser would have answered *no* to, three times

Had the specimen been flat, the row would have reached `:87`'s `GenericDialog`. The harness's
always-on dismisser suppresses it with an options string naming no key, and
`getNextBoolean`'s macro branch is a **presence** test rather than a value read
(`GenericDialog.java:1348-1350`) — so all three checkboxes come back clear, `Use titles as
labels` included, although `:20` initialises that static to `true`. The stack such a click
built would have carried no slice labels and would have closed both sources.

That is the opposite of what reading `:17-20` suggests, and it is `stack_inserter.py`'s
finding from the other side: what the dismisser leaves behind is the macro fork's answer, not
the widget's default. The three string fields are unaffected — `getNextString` reads the
field's own text back — which is why `Name:` still answers `Stack`.

## 5. What the port reaches

All of it: `convert`, `findMinMaxSize` and `exclude` are built over primitives this package
already had. Three lines are not transcribed and all three are the macro Recorder —
`setSmartRecording` (`:96`) and the `IJ.recording()`-guarded `recordCall` (`:130-131`) —
under `ij1/duplicator.py`'s standing ruling that a guarded Recorder branch is named rather
than stubbed.

Two things landed with the module and neither is a mechanism:

* **`Colors.decode(String, Color)`** (`Colors.java:150-171`), which `:111` turns the dialog's
  `Fill color:` field into. Its named half is `roi_defaults_dialog.get_color`, already the
  transcription of `Colors.getColor`, and is read from there rather than respelled. The
  eight-digit form's alpha is dropped and said to be dropped: a colour is an `(r, g, b)`
  triple in this package and this row's one consumer forces opacity anyway.
* **`ImagesToStack.run(ImagePlus[])`**, the static door at `:39-43`. It skips the count guard
  and the dialog entirely, so a one-element array is legal through it and the refusal above is
  unreachable — which is the difference the Recorder records at `:131`.

## 6. Five statements of ij1 this transcription names rather than writes

| where | what |
| --- | --- |
| `:50` | `boolean scale = false;` — a local nothing reads |
| `:282` | `Calibration cal = images[i].getCalibration();` — the same, one line above a statement that calls the getter again |
| `:120-122` | the empty-filter notice has **no `return`**, so the row falls through to an empty `convert` and `:229-230` answers null |
| `:59-63` | `images` is as long as the window list and keeps its tail; `findMinMaxSize` compacts it in place at `:285`, which is why `:119` can re-walk its own output |
| `:261-267` | one `COLOR_256` image forces the whole stack to RGB in either order, because `:262` assigns where `:267` only raises and `rgb` is 33 |

Two more are arithmetic rather than dead code, and both are easy to read backwards:
`width`/`height` are the largest width and the largest height taken **separately**, while
`minWidth`/`minHeight` are the smallest-**area** image's pair — so a 100×1 beside a 1×100 asks
for a 100×100 target neither image has. And `cal2` is seeded from `images[0]` at `:251`
*before* `exclude` has dropped anything, so a filter that excludes the first image still takes
its calibration as the one the rest must match.

## 7. A figure in another module that this row corrected

`ij1/calibration.py`'s `Calibration.equals` docstring said *"Four callers in ij1"* and named
`ScaleDialog:109`, `ImageProperties:195`, `Calibrator:196` and `FFTMath:154`. `:283` is a
**fifth**, and it belongs on the same side as `FFTMath`: both ask whether two *different*
images are calibrated alike, where the other three ask whether a user edited one. The
docstring is corrected in place and `tests/test_images_to_stack.py` now greps `build/ij1src`
for the set, so the count has an oracle rather than a reading.
