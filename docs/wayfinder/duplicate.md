# `Image ▸ Duplicate...` — what ij1 1.54p actually does

`ij.plugin.Duplicator`, measured before a line of
[`src/pyfiji/ij1/duplicator.py`](../../src/pyfiji/ij1/duplicator.py) was written.
[#94](https://github.com/aseeber/PyFiji/issues/94).

- **Reference:** [`duplicator-reference.tsv`](duplicator-reference.tsv) — 544 rows, 45
  columns, twelve windowless groups. 535 `OK`, 7 `THREW`, 2 `NULL`. Plus
  [`duplicator-interactive.tsv`](duplicator-interactive.tsv) — 20 rows of the modal door in
  its **own launch**, 16 `OK` and 4 `NULL`. 564 rows in total, and the split is itself a
  measurement (§15). Nineteen of the 544 are the boundary and one-condition-short rows the
  mutation pass earned (§16).
- **Environment:** [`duplicator-env.tsv`](duplicator-env.tsv) and
  [`duplicator-interactive-env.tsv`](duplicator-interactive-env.tsv) — `ijPrefs` empty
  **before and after** on both launches, `Prefs.loaded` false, `IJ.recording()` false,
  `Interpreter.batchMode` false, no ImageJ instance. 26 specimens, 13 selections.
- **Generator:** [`tools/duplicator_reference.js`](../../tools/duplicator_reference.js) under
  the bundled JRE's `jjs`, with **no Fiji running and no file opened**
  ([`measuring.md`](../agents/measuring.md) §3), run twice — once bare and once with
  `-- intr`.
- **Diff:** `python tools/duplicator_survey.py --compare` — 19,620 cells, 557 rows agreeing,
  **0 disagreeing**, 6 refused by name and 1 the reference could not measure.

## 1. Four doors, and the menu row is a fifth thing that chooses between them

    run(imp)                            :230-289   the whole stack, cropped to the selection
    crop(imp)                           :295-347   one slice, cropped
    run(imp, first, last)               :350-398   a slice range
    run(imp, c1,c2, z1,z2, t1,t2)       :401-471   a subvolume of a hyperstack

smFRETanalyzer reaches two of them **thirteen times**, and not through the names anyone would
guess. `ImagePlus.duplicate()` (`ImagePlus.java:2521`) is `run(imp)` bracketed by a
`deleteRoi`/`setRoi` pair, so it **never crops**; `ImagePlus.crop()` (`:2549`) is `crop(imp)`
with no bracket, so it **always** does. One class, two wrappers, and the difference between
them is two lines in `ImagePlus` rather than anything in `Duplicator`.

That is also why the row is `Image ▸ Duplicate...` and not `Image ▸ Crop`:
[`smfret-calls.md`](smfret-calls.md) has the mapping, and `Image ▸ Crop` is `ij.plugin.Resizer`
at `arg=crop`, which never calls `ImagePlus.crop`.

## 2. The row that ended the JVM

`run(String)`'s first statement is `imp = IJ.getImage()`, and `IJ.getImage()` with nothing
open and no ImageJ instance is **`System.exit(0)`** (`IJ.java:1810-1811`) — not a refusal that
returns and not an exception that unwinds:

```java
ImagePlus img = WindowManager.getCurrentImage();
if (img==null) {
    IJ.noImage();
    if (ij==null) System.exit(0); else abort();
}
```

It ate the reference sweep **three times**. No exception, no stack trace, exit status
**zero**, and a log that looked like a run which had simply stopped early. Measured in its own
launch (`build/probe94.js`, gitignored) because it cannot be measured in a shared one.

Two things follow, and the second is the one that generalises.

**PyFiji returns `None` instead, and every caller tests for it** — a declared divergence, on
three grounds: a library that can terminate its host process is not a library and PyFiji is
imported by a test suite; `ij==null` is *ij1's* test for "am I a headless helper" and PyFiji's
equivalent state is the state the whole suite runs in, so the exceptional arm would be the
normal one; and the observable is identical either way, because `noImage()` has already shown
the dialog and set `Macro.abort`. `tools/duplicator_survey.py`'s `KNOWN_DIVERGENCES` has the
cell and `IJ.get_image`'s docstring has the argument.

**And the reference now rewrites its table at every group boundary.** The standing rule was
that a writer which only flushes on `close()` loses the whole run to one throw; this subject
sharpened it, because two of its three stalls were **not throws** — one was this `System.exit`
and one was an AWT deadlock. Neither would have left a byte behind, and both looked exactly
like a run that stopped early. The cost is thirteen rewrites of a small file; the gain is that
a stalled launch is a *partial reference naming the group it died in*.

## 3. The same selection, three answers, decided by which door

The sharpest thing this class does. A selection wholly outside the image gets **three
different** treatments:

| door | mechanism | answer |
| ---- | --------- | ------ |
| `run(imp)`, `crop(imp)` | `cropRoi` (`:690`) | **throws** `IllegalArgumentException("Selection is outside the image")` |
| `run(imp, first, last)` | `roi.getBounds()` straight to `ImageProcessor.setRoi` (`:352-354`) | **a 0×0 image** — `setRoi` *intersects* (`:855-866`) and answers `0,0,0,0` |
| `run(String)` | detects the case itself at `:49-55` | **the whole plane**, for a hyperstack — see §4 |

`run(imp, first, last)` is the one door that does not go through `cropRoi`, and that is the
whole of the difference: same input, two answers, three lines apart in two methods of one
class. `image_processor.set_roi` carries the citation at the line that clips.

`cropRoi` itself has **five** outcomes (`:674-692`): no selection → `null`; no *image* → the
selection **unclipped**; zero bounds → `null`; hanging off the edge → the intersection;
nothing left after clipping → the throw.

**A rectangle cannot reach the zero-bounds arm, and the reference is what says so.**
`Roi(x,y,w,h)` clamps width and height up to 1 in its constructor (`Roi.java:148-149`), so
`new Roi(5,5,0,0)` is a 1×1 selection. The arm *is* reachable — by a collinear `PolygonRoi`,
whose bounds are genuinely flat — and that specimen is the one row where `run(String)` builds a
duplicate, titles it, props it, and then **drops it** (`:104-106`).

**And a non-area selection is `resetRoi()`, not its bounds.** `ImagePlus.getProcessor` tests
`roi!=null && roi.isArea()` and its `else` is `ip.resetRoi()` (`:1120-1125`), so a `Line`
across the middle of a 12×9 image duplicates the **whole plane**. A first draft that read the
bounds unconditionally answered 8×6 for the diagonal and 8×1 for the horizontal; the `line`
and `hline` rows of every `crop` and `dup` group are what corrected it. `run(imp)` reaches the
same rule by a different road — `cropRoi`'s result is used only `if (roi2.isArea())` (`:236`) —
so the two doors agree here and disagree three lines later.

## 4. What `run(String)` computes twice, and the first write is dead

```java
:48   boolean roiOutside = false;
:49   if (roiA!=null) {
:51       if (r.x>=imp.getWidth() || ...) {
:52           ignoreSelection = true;
:53           roiOutside = true;
:60   duplicateStack = staticDuplicateStack && !IJ.isMacro();
:61   ignoreSelection = (staticIgnoreSelection||ignoreNextSelection) && Macro.getOptions()==null;
```

**`:61` overwrites `:52` unconditionally**, nine lines later. So the "selection is outside the
image" guard survives only as `roiOutside`, and `roiOutside` is read in exactly one place —
the hyperstack fork's `imp.deleteRoi()` at `:64-65`. On every other path the selection stays,
and the same click therefore does three different things:

* a **single image** duplicates to a **0×0 image**, shown, titled and propped;
* a **stack** with `duplicate` requested **throws** out of `cropRoi`;
* a **hyperstack or composite** duplicates the whole plane, because `roiOutside` deleted the
  selection first.

All three measured, in the `cmd` and `intr` groups at `roi=rout`. The dead store is
transcribed and named rather than dropped, because a reader who "fixed" it would change all
three answers at once.

## 5. Two stores of *where we are*, and one click reads both

`setCurrentSlice` (`ImagePlus.java:1823-1829`) is **three `if`s with no `else` and no
fallback**:

```java
currentSlice = slice;
if (nChannels==stackSize) updatePosition(currentSlice, 1, 1);
if (nSlices==stackSize)   updatePosition(1, currentSlice, 1);
if (nFrames==stackSize)   updatePosition(1, 1, currentSlice);
```

A flat index is turned back into a `(c,z,t)` triple only when **one axis spans the whole
stack**. For a real hyperstack — 1×3×2 — none of the three tests holds and the triple is left
where it was, so `setSlice(3)` moves `currentSlice` to 3 and leaves `getZ()` answering **1**.

`Duplicator` reads **both stores in one click**: `duplicateHyperstack` takes its z and t range
from the *triple* (`:568-569`) while `run(String)`'s tail restores the *index* (`:113`). So a
click over slice 3 of a 1×3×2 hyperstack duplicates `z=1` and then asks the output for slice 3.

PyFiji derived `current_slice` from `position` until this ticket — one store where ij1 has two,
right for every specimen whose stack is one axis (`st8`, `tser`, `cmp1`) and wrong for the
three that are not. What made it visible is precisely that one command reads each store once:
either reading alone would have agreed.

ij1 writes `currentSlice` **unclamped** here; `getCurrentSlice()` is where the `<1` and
`>stackSize` repairs happen (`:1816-1820`), so a stale index is corrected on the way *out*.

## 6. Two stores of a composite's display range, and one line answers from each

`getDisplayRangeMin()` on a composite reads `lut[c].min`; `getProcessor().getMin()` does not.
They are two stores of one quantity, and `run_hyperstack`'s **single-channel** arm hands the
duplicate the LUT's pair:

```java
:449   imp2.setDisplayRange(lut.min, lut.max);
```

`LUT.min`/`max` are plain `double`s with no flag beside them (`LUT.java:11`), and
`createLutFromColor` leaves them at **0/0**. So on the `cmp8` specimen a single-channel crop
of **channel 1** answers `(0.0, 0.0)` while its own processor answers `(0.0, 255.0)` — and
**channel 2** answers `(0.0, 255.0)` from both, because its LUT came from `CompositeImage`'s
own `wrap`. One line of code, two answers, decided per channel.

This is the second reference to move on that fact (#91's `copyLuts` rows were the first) and
it is why `lut_from_color` stopped spelling *"unset"* as `None`: an unranged LUT reports 0/0,
which is a value and not an absence.

`ColorProcessor.setMinAndMax` is the same trap one level down and is **a pixel edit**, not a
display setting (`:161-186`, with `applyTable` forcing alpha opaque at `:629-642`) — #91's
finding, and it applies here too because `createImagePlus`'s `setProcessor` half decides the
new image's range from the pixels it was handed.

## 7. `crop(imp)` is a one-slice crop, except when it returns three

The first four lines can send the whole call somewhere else (`:296-300`):

```java
if (imp.getNChannels()>1 && imp.getCompositeMode()==IJ.COMPOSITE) {
    int z = imp.getSlice(), t = imp.getFrame();
    return run(imp, 1, imp.getNChannels(), z, z, t, t);
}
```

So `imp.crop()` on a composite in COMPOSITE mode is not a one-slice crop at all — it is a
one-`(z,t)` crop of the **whole channel axis**. The reference's `cmp1` row comes back with
three slices, and `getCompositeMode()` answering **-1** rather than 0 for a non-composite
(`ImagePlus.java:3585-3590`) is what keeps a non-composite out of the arm. A transcription that
guessed 0 would pass every row here and fail the first caller that compared against `IJ.COLOR`.

The other unobvious part is the **slice label** (`:311-331`):

* with a stack, the current slice's label becomes the output's `Slice_Label` **property** — a
  property, because the output has one slice and no stack to hang a label on;
* unless it is over 250 characters, contains a newline **and** contains `0002,`, in which case
  it is DICOM metadata and goes into `Info` instead (`:315-316`). Three conditions, all three
  required; the `stdcm` specimen carries all three at once;
* without a stack, the input's own `Slice_Label` property is copied instead (`:327-331`) — and
  that arm is **redundant**, because `:310`'s `setProperties(getPropertiesAsArray())` has
  already copied the whole `setProp` map, `Slice_Label` included. The property does survive a
  crop of a single image; these five lines are not what makes it. Found by the mutation pass
  (§16), which is the only way a redundancy inside one method gets noticed.

And the **colour model** (`:320-326`): for a composite the output processor takes the front
channel's LUT, or **null** in GRAYSCALE mode. That is the one cell where `cmp8` and `cmpgs` —
identical specimens but for the mode — differ.

## 8. Three stack doors, three colour models — and all three arguments are dead

| door | new stack's colour model |
| ---- | ------------------------ |
| `run(imp)` (`:258`) | `imp.getProcessor().getColorModel()` |
| `run(imp,first,last)` (`:370`) | the same |
| `run(imp,c1..t2)` (`:418`) | **null** |

One argument different in one constructor call, three lines from its siblings — and reading it
as a divergence is wrong, which the mutation pass is what established. `ImageStack.addSlice`
overwrites it on the **first slice added**:

```java
if (nSlices==0) { cm = ip.getColorModel(); min = ip.getMin(); max = ip.getMax(); }
```

`ImageStack.java:115-119`, and every one of the three doors calls `addSlice(label, ip)`
immediately after constructing its stack. So the third argument is **dead on all three**, the
palette the output actually gets is the **cropped slice's** own, and `:418`'s null is not a
subvolume losing its palette — it is a line that could say anything. #91 found the same dead
line at `Concatenator:165`; this is its second and third instances, in one class, three lines
apart. All three are transcribed anyway, because ij1 wrote them.

Two smaller facts on the same road:

**`ImageProcessor.getColorModel()` materialises a grey ramp when there is none** (`:159-166` →
`:2668-2681`), so "no palette" digests as `e6899eaa…` rather than as `-`. A column that records
the model has to be read knowing that: the absence has a fingerprint. It is also *why* the
argument cannot matter — the value it is overwritten with is never null either.

**`COLOR_256` cannot survive a duplicate.** `setProcessor2` derives the type from the
processor's *class* — a `ByteProcessor` is `GRAY8`, full stop (`ImagePlus.java:794-805`) — and
with `width==0` on a fresh `ImagePlus` that answer is assigned rather than merged
(`:802-803`). The palette rides across on the colour model, so an indexed image duplicates to
an 8-bit image that still *looks* indexed and no longer says so. The `c256` row is one cell
wide and this is it.

**And `run(imp,first,last)`'s output shape is decided by a property of the input that no
argument mentions** (`:382-386`):

```java
boolean tseries = imp.getNFrames()==imp.getStackSize();
if (tseries) imp2.setDimensions(1, 1, size); else imp2.setDimensions(1, size, 1);
```

`run(imp, 2, 3)` gives `1/1/2` on a four-frame t-series and `1/2/1` on a four-slice z-stack.
Nothing about the call says which. There is no composite wrap and no `copyLuts` on this door
either, so a range of a composite comes back a plain stack.

## 9. Two dialogs, and the interactive door is not the macro door

`showDialog` (`:473-535`) is the flat one, `showHSDialog` (`:589-668`) the hyperstack one, and
which is used is decided at `:63` by `imp.isHyperStack() || imp.isComposite()`. **The
hyperstack fork returns at `:69`**, so nothing in `run`'s tail — the calibration shift, the
`UniqueName` property, the cropped-shape block, the slice restore — happens for a hyperstack.
Two commands wearing one label.

Three things a **macro** click cannot do, all `!isMacro` guards:

* `duplicateStack` is forced false at `:478`, so a macro must say `duplicate` explicitly while
  a click inherits `staticDuplicateStack` from the previous click;
* `ignoreSelection` is forced false at `:61` by `Macro.getOptions()==null`;
* the two statics are **not written back** (`:527-530`), so a macro leaves no trace for the
  next click.

So this row is *stateful across clicks* and stateless under a macro, and the reference measures
both doors on the same specimens for that reason.

Each range's fallback differs from the other's **in one word**: `showHSDialog`'s `lastX` falls
back to **`firstX`** (`:637`, `:648`, `:659`) where `showDialog`'s falls back to the **stack
size** (`:518`). So `channels=2` means *channel 2 only* and `range=2` means *2 to the end*.

Two more that a reading skips. `getNewTitle` **can answer null** (`:537-552`), and the default
title a click offers for a stack is the **current slice's label** — through
`getShortSliceLabel`, which truncates at the first newline, drops a trailing extension of under
six characters and returns null over 60 characters (`ImageStack.java:352-366`). So the
300-character DICOM label offers `0002,0000 Group Length: 190` as a title and a merely long
label offers nothing. And the two listeners bind the widgets **in both directions**: typing in
the range field **ticks Duplicate stack** (`:704`), which no label on the dialog says, while
ticking that box rewrites the title back to the image's name — until `titleChanged` latches and
the binding stops (`:698-716`).

## 10. `wasCanceled()` is a getter with a side effect

```java
public boolean wasCanceled() {
    if (wasCanceled && !Thread.currentThread().getName().endsWith("Script_Macro$"))
        Macro.abort();
    return wasCanceled;
}
```

`GenericDialog.java:1175-1180`. ij1 has a `wasCanceled` **field** (`:55`) *and* a same-named
**method**, and only the method aborts — and every one of its callers in the ij1 tree uses the
**method**: `Duplicator:503`/`:628`, `Concatenator:383`, `Filters3D:57`, `FolderOpener:607`
among them. PyFiji had only the field, so a cancelled dialog left the macro running.

Two things this cost, and both are about the instrument rather than the subject.

**It was found by a column nothing diffed.** The reference had been measuring `abort`, `log`
and `error` per row and comparing **none** of them — `--compare` reported 1635 cells and three
of them were non-default. The test that found it is the one asserting the reference's own
*shape*, not any of the twelve that assert its cells. #92's fifty-fourth caution, second
instance, and this time the uncompared column was on the *output* side.

**And a committed comment had it backwards.** `url_opener.py`'s note at `:69` said the caller
reads *"a field, as ij1's is"*. It reads the method, as every ij1 caller does; the `abort`
column is what disproved it, and the comment now says so at the line.

PyFiji has no interpreter thread, so the second conjunct is always true and the property is
`if self._was_canceled: macro.abort()`. The setter is a plain store — only the **read** aborts.

## 11. `Macro.setOptions("")` is not "a macro with no options"

`Macro.setOptions` **removes** the table entry for an empty string (`Macro.java:99-100`), so
`""` means *no macro at all*. `GenericDialog` latches `macro=False` in its constructor
(`:120-121`) and then shows a **real modal dialog**.

That is a trap on **both** sides of the port, and it cost a stall on each.

* In the reference it wedged the `jjs` worker inside `setVisible(true)` past the 8-second join,
  which is the `WORKERSTUCK` marker in the `answer` cell — the one row of 545 the instrument
  could not measure. It is named rather than left as `outcome=NULL`, which would have been
  indistinguishable from a command that legitimately returned null.
* In PyFiji it hung the test suite **forever** — the same finding on the Python side. The
  suite ran past 600 s, and a faulthandler dump pinned it to a tier-3 test driving the
  `<empty>` `cmd` row into `ui/generic_dialog.run_modal`, reachable only because another test
  file had left `ui/`'s show listener installed. The fix is an autouse fixture that clears the
  listener, so a leaked one now **raises instead of blocking**: the failure mode can never
  again be "the suite never finishes".

`Macro.getOptions` also **appends a space** (`:90`), and it is load-bearing: `getValue`'s third
branch returns the default when it cannot find a space after a value, so an unpadded string
loses the *last* option in it.

## 12. One label, three surfaces — and the label `IJ_Props.txt` declares is on none of them

`Menus.java:183` puts `Duplicate...` on the menu bar with `Ctrl+Shift+D`, and a click reaches
this class from **three** surfaces: the menu bar, the ROI popup
(`image_canvas.ROI_POPUP_ROWS`) and the image popup.

`IJ_Props.txt`'s `popup06` is `Duplicate Image...`, and `duplicator.py`'s first draft
registered it. **The running Fiji has that label nowhere.** `command-inventory.tsv`'s
`<popup>` block has thirteen rows and its third is `<popup> > Duplicate...`, filed to
`ij.plugin.Duplicator` by rule — because Fiji's `MacroInstaller` rebuilds that popup out of
`macros/StartupMacros.fiji.ijm`'s `pmCmds`, so the props key never runs.

`tools/command_survey.py --check` caught it, in the one direction
[ADR 0005](../adr/0005-fiji-window-target.md) does not license: PyFiji answering a command
Fiji has not got. And the correction **costs nothing**, because Fiji's popup row carries the
same label as the menu bar's — so one registration lights all three surfaces. That shows in
the ratchets: `NotBuilt` moves by **7** and `runs` by **5**, the first of the twelve built rows
to move two leaves at once, and the first demonstration of `ROI_POPUP_ROWS`' standing claim
that its eight rows are *eight leaves and zero commands*.

`BUILT_LABELS` stays a tuple, with the measurement written beside it: the day PyFiji builds its
own props-fed image popup, that surface **will** draw `Duplicate Image...` on a bare checkout,
which is [ADR 0017](../adr/0017-menu-row-sources.md) §6's tiers applied to a *label* rather
than to a row count.

## 13. The refusal this ticket lifted, and the copy is not the point

`RGBStackMerge:286-288` had refused by name since #90, because `Duplicator` did not exist:

```java
if (isDuplicate(i, images)) imp2 = imp2.duplicate();
stacks[i] = imp2.getStack();
```

The arm matters for `:288`, not for `:287`. Taking the **duplicate's** stack is what gives two
channels **independent** stacks, each starting at plane 1, under `keep=false`'s per-plane
`deleteSlice(1)` (`:308-309`). A two-plane source picked twice now comes back
`[10, 10, 200, 200]` in (c,z) order; sharing one stack would have put channel 2's first bite on
plane 2 and then run off the end.

**No reference row reaches it.** `isDuplicate` is **identity, scanning backwards**
(`:344-351`), and both the survey and the generator build a fresh `ImagePlus` per slot — so
eight recipes repeat a channel *name* and none repeats an object. The test aliases deliberately
and says why; a click reaches the arm by picking the same window twice.

`Concatenator.isDuplicated` scans **forward** over the same array and answers the opposite way
round (#91 §4): two private predicates of one name in two neighbouring classes.

## 14. What is not transcribed, and why each one is named

* **`straightenRotatedRect` (`:152-225`) and the whole `RotatedRectRoi` fork.** PyFiji has no
  `RotatedRectRoi` — [ADR 0007](../adr/0007-image-data-model.md) §6 draws the rectangle and
  nothing else — so `isRotatedRect` at `:43` can never be true. It also needs
  `CanvasResizer.expandStack`, `ImageProcessor.rotate` and `translate`, `Toolbar`'s background
  colour and `Overlay.clear`: four classes for one arm no PyFiji gesture can reach. The flag is
  a constant `False` so the arms stay visible.
* **`ShapeRoi.and` (`:684-687`) for any shape but a rectangle.** For two rectangles it is plain
  arithmetic, which is transcribed. For anything else it is `java.awt.geom.Area`, and ij1's
  answer for the `poly` specimen is bounds `(-1,1,8,7)` — not the arithmetic intersection of
  anything. So a non-rectangular selection that needs clipping **refuses by name**
  (`UnclippableRoi`, a `NotTranscribed` subclass so `Executer` re-raises it by identity per
  [ADR 0018](../adr/0018-refusal-classes.md)) and the survey's `NOT_ANSWERABLE` names it — the
  six refused rows of `--compare`.
* **`Recorder`** — `recordCrop` (`:118-137`) and four `recordCall` sites. `IJ.recording()` is
  false and the Recorder is fog on the map, so each is a guarded branch that does nothing; the
  guards are transcribed.
* **`ImagePlus.getWindow()` at `:585`** — `IJ.wait(50)` under a macro when the output got a
  window. PyFiji's `show` hands the window to a listener and `win` is opaque, so the wait has
  nothing to wait for.
* **`VirtualStack`.** `stack.isVirtual()` is read on two doors (`:239`, `:356`) and decides
  whether `imp2.setDisplayRange(min, max)` is called (`:275-276`, `:387-388`) and whether the
  progress bar shows. ADR 0007 §5 has no virtual `PlaneSource`, so both lines are **dead in
  PyFiji's world and live in ij1's** — the distinction
  [`thirty-two-bit-conversion.md`](thirty-two-bit-conversion.md) §"two dead lines" draws. The
  consequence is worth stating: `min` and `max` are read at `:240-241` and `:357-358` on
  **every** duplicate and used on no reachable path.
* **`active[]`**, the composite's per-channel *shown in the blend* flags (`:435-442`). PyFiji
  has no store for them; `composite_image.copy_luts` names the same gap for the same reason.

The suite asserts each of these as **reachable-and-refusing** or **unreachable**, which are two
different claims and only one of them is a gap.

## 15. What the instrument needed

**Two launches, and the split is a measurement.** `jjs duplicator_reference.js` runs the twelve
windowless groups; `jjs duplicator_reference.js -- intr` runs the modal door alone. They are
separated because a JVM that has already **built and disposed** AWT dialogs is not a clean host
for a modal one: the `listen` group constructs seven `GenericDialog`s and disposes each, and
after that the first modal `setVisible(true)` took tens of seconds to unblock its thread on one
run and **never** unblocked on the next two — with the OK dispatched directly, and again on the
EDT through the Button's own `dispatchEvent`, which is `command_effects.js`'s proven click. In a
fresh JVM the same rows run in under a second each. Splitting is cheaper than diagnosing AWT,
and it is honest: each table records which instrument produced it.

**A Nashorn `null` can pick the wrong overload, and the harness's answer then reads as ij1's.**
`ImageProcessor` has `setRoi(Roi)` and `setRoi(Rectangle)`, and a JS `null` fits both — so
`ip.setRoi(null)` threw `NoSuchMethodException: Can't unambiguously select…` on three rows and
the message went into the `answer` cell as though ij1 had produced it. The named overload
`ip["setRoi(java.awt.Rectangle)"](rect)` is the fix, and the Rectangle arm is the right one to
measure because it is `resetRoi()` (`ImageProcessor.java:845-846`), which is what
`ImagePlus.getProcessor` takes for a non-area selection (§3).

**`IJ.log` writes nowhere under `jjs`**, so the private static `IJ.logPanel` gets a bare
`ij.text.TextPanel` by reflection (#91's rule) — needed here for `duplicateHyperstack`'s
`IJ.error` and `run`'s progress status, both of which are reference columns.

**Recipe has to be in the table, wherever it came from.** `extra` — the fifth argument that
adds an overlay, hides one, or sets `changes` — goes into the `note` cell, because
`group`/`specimen`/`roi`/`arg` name every *other* input a row has. Without it the mirror built
four selection-less images and disagreed on the `overlay` column for a reason the table could
not express, and an `{overlay: true}` two rows from an identical `{hideOverlay: true}` is the
case that makes the omission fatal rather than untidy.

**And a row builder that omits a column its siblings record is a bug in the instrument.**
The `imp=null` `cropRoi` case is built by its own small IIFE rather than by `dupRow`, and it
wrote no `abort`, `log` or `error` — so exactly one cell of the whole table disagreed, and it
disagreed because the **reference** was wrong. Fixed at the point of measurement and
re-measured, with one cell moving (`-` → `false`) and `IJ_Prefs.txt` byte-identical.

**A timed-out join has to be marked.** The first `setVisible(true)` of a JVM pays a one-off AWT
cost that a per-row timeout has to tolerate, so "slow" and "never" are two states and
`WORKERSTUCK` in the note is what keeps them apart (§11).

## 16. What the mutation pass asked for

`build/mutate94.py` (gitignored), three runs: **78 mutants, 54 killed, 24 survived**, then
**78/70/8** once the survivors were worked, then the same again on a clean run. Recording what
it earned rather than the count, because a pass that only counts kills has not been read — and
all eight survivors are lines that are **redundant in ij1 itself**, each with a proof rather
than a gap behind it.

*(Three runs and not two, because the second one is not trustworthy: two of its target test
files were rewrapped mid-run. The edits were docstring-only and cannot move an assertion, but
the harness's own header forbids touching a target while it runs precisely so that nobody has
to make that judgement — `CONTEXT.md`'s fifty-first caution, whose whole point is that a
tainted run looks like a successful one. The third run is the one the numbers come from.)*

**Nineteen reference rows, and they are all *boundaries* or *one-condition-short* cases.** The
first 525-row reference had breadth — eighteen specimens across ten selections and four doors —
and no edges, which is a shape of gap a cross product produces on its own. What closed:

* **Three boundary selections.** `rfull` (0,0,12,9) sits exactly on `cropRoi`'s clip test
  (`:684`'s `bx+bw > w`, false by one); `redge` (x == width) and `rneg` (x + width == 0) sit on
  `run(String)`'s two outside tests (`:51`'s `>=` and `<= 0`). `rout` is *far* outside and
  `rpart` well over the edge, so neither could tell `>` from `>=` at either site. Driven
  through `croproi` and `cmd` only — a boundary belongs where it is adjudicated, and adding
  three entries to `ROI_ORDER` would have cost 51 rows for one cell each.
* **Four labels, each one condition short.** `crop`'s DICOM test (`:315`) needs *over 250
  characters*, *a newline past index 0* and *`0002,`*, and one specimen satisfying all three
  proves none of them load-bearing. `dcmshort`, `dcmnonl`, `dcmuntag` and `dcmlead` drop one
  each — the fourth being the boundary inside the newline test, `find("\n") > 0` rather than
  `>= 0`.
* **Four more specimens.** `g8sl`, a single plane carrying a `Slice_Label` **property**, for
  `crop`'s `else` arm (`:327-331`); `stempty`, an empty label on the current slice, for
  `getNewTitle`'s `:544-545`; `cmp2`, a two-channel two-slice **COMPOSITE-mode** composite,
  the only shape whose `singleComposite` is false while `isComposite()` is true (`:562-567`);
  and `hypcal`, a calibrated hyperstack, because the one calibrated specimen was a single plane
  and no row had reached `:454-456`'s origin shift through the subvolume door.
* **Four macro option strings.** `duplicate` and `use` on a stack, which are the only spellings
  with **no `title=`** — with one, `getNextString` returns the macro's value and `getNewTitle`'s
  answer is discarded, so `legacyMacro` (`:479`) was unobservable on every row. Plus
  `range=2-4` and `range=1-3`, ranges open at *one* end, which is what `:82`'s `||` is for.

**Ten tests, for lines no reference column can reach**, and six of them are **inertness proofs**
rather than kills — a different claim, written as one, because a survivor with a proof behind it
is not a thin test (`CONTEXT.md`'s twelfth and forty-second cautions).

Live and unmeasurable, and each one is a **kill** once the test exists: `:93`'s output clone,
which needs `ignoreSelection` **and** a selection outside the image and so is reachable only
through `ignoreNextSelection()`; `setCurrentSlice` storing unclamped while `getCurrentSlice`
repairs; `crop`'s `:296` needing *both* conjuncts, which needs a one-channel COMPOSITE
composite; and `:2659`'s shallow clone, where the observable that separates it from a deep one
is a mutable field's **identity** rather than its value.

Inert with a proof, and **every one is a redundancy inside ij1**: `:272`'s `0`, overwritten by
`copyLuts`; `:327-331`'s `Slice_Label` copy, already done by `:310`'s
`setProperties(getPropertiesAsArray())`; `:478`'s `!isMacro`, already done by `:60`; `:574`'s
`IJ.error`, unreachable because `cropRoi` throws first; `:84`'s `|| getStackSize()==1`, already
done by `:231-232`; and the three stack doors' colour models (§8). All stay, because ij1 wrote
them — `CONTEXT.md`'s thirty-ninth caution, six times in one class.

**One committed claim withdrawn, and its test was tautological.** §8 above used to say a
subvolume of an indexed image loses its palette where a whole-stack duplicate keeps it, and
`duplicator.py`'s docstring said it too. `ImageStack.addSlice` overwrites the constructor's
colour model from the first slice (`ImageStack.java:115-119`), so all three doors' third
argument is dead. The test that "confirmed" it passed for two unrelated reasons — its `c256`
specimen is a single plane, so `run(imp)` delegated to `crop(imp)` and built no stack, and its
`st8` specimen had no palette to lose. Two mutants swapping each door's argument for the
other's survived, which is what asked the question.

**One near-miss in the transcription, found by a test that could not be written.** `:60` is
`staticDuplicateStack && !IJ.isMacro()` and PyFiji had `not IJ.macro_running()` — the exact pair
`IJ.macro_running`'s own docstring warns about (`isMacro()` is
`macroRunning || Interpreter.getInstance()!=null`). It is one predicate *here*, because PyFiji
has no interpreter, and the substitution is now named at the line. Writing the test is what
surfaced it: the guard is false on every measured row on **both** sides, because neither
instrument goes through `IJ.run`, so `:478`'s options test is what actually clears the flag.

**And one bug in the instrument, which the new specimens caused and the old ones hid.** `crop`
writes the current slice's label into a `Slice_Label` **property**, and `propsOf` wrote property
values raw — so four labels with newlines in them **added rows to the TSV**, and the reader
crashed three columns later pointing at the wrong thing. `infoOf` had been escaping its own
column since the first draft, which is exactly the trap: one column's guard reads as the
writer's. Both fixed at the writer — `row()` now escapes every cell — and the values are
abbreviated the way `Info` and the labels already were.

*(The harness has one cosmetic side effect worth knowing before it is read as a leaked mutant:
`read_text`/`write_text(newline="")` round-trips a CRLF working copy to LF, so `git status` shows
every target modified mid-run with an empty `git diff`.)*

## 17. Verification

- `python -m pytest` — the whole suite green.
- `python tools/duplicator_survey.py --compare` — **564 rows, 19,620 cells, 557 rows agreeing,
  0 disagreeing, 6 refused by name, 1 unmeasured.**
- `python tools/command_survey.py --check` — 425 registered commands name a label Fiji has.
- The neighbouring references re-run and still agree cell for cell: `rgb_stack_merge` (109
  rows), `concatenator` (123), `convert32` (174), `tiff_writer`, `gaussian_blur` (546),
  `filters3d` (734), `image_calculator` (1170).
- `IJ_Prefs.txt` byte-identical across every `jjs` launch, on both of this ticket's.
