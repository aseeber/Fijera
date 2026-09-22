# `Image ▸ Stacks ▸ Tools ▸ Grouped Z Project...` — one row, four statements, somebody else's engine

[#368](https://github.com/aseeber/PyFiji/issues/368). The row runs.

`ij.plugin.GroupedZProjector` is eighty-seven lines and owns no pixel loop. Four statements of
`groupZProject` (`:39-45`) re-cut the input's dimensions, call
`ZProjector.doHyperStackProjection`, and put them back:

```java
imp.setDimensions(1, groupSize, projectedStackSize);   // :39
ZProjector zp = new ZProjector(imp);                   // :40
zp.doHyperStackProjection(true);                       // :44
imp.setDimensions(dim[2], dim[3], dim[4]);             // :45
```

A plain 17-slice stack is `1 x 17 x 1`. Told it is `1 x groupSize x (17/groupSize)`, the
hyperstack arm's frame loop walks the groups and its `startSlice`/`stopSlice` arithmetic
(`ZProjector.java:435-436`) lands on exactly the slices of one group. **The grouping is a
relabelling of the axes, not a partition of a list**, and the input never knows: it is handed
back four statements later with the same three numbers and the same pixels.

## 1. The ticket for a four-statement class built a 48-line engine arm

`ZProjector.doHyperStackProjection` (`:414-464`) had been a named absence in
`src/pyfiji/ij1/z_projector.py` since [#39](https://github.com/aseeber/PyFiji/issues/39) —
*"hyperstacks are the map's fog"*. The row that named it **could not discharge it**:
`Z Project...` reaches that branch only when `setDefaultBounds` finds a hyperstack in front,
and building it for that row's sake would have been building it for a shape the row's own
reference never had.

This row reaches it on a **plain stack**, by lying to it about the shape, and it is the only
caller in the 1.54p tree that calls the method directly. So the ticket for a class with no
arithmetic is the ticket that built the arithmetic, and the row it unblocks is one menu away:
`Image ▸ Stacks ▸ Z Project...` now projects a hyperstack channel by channel where it used to
refuse by name. `tests/test_zproject.py` is where that half is asserted — three of its tests
asserted the refusal and now assert the answer.

What is still missing inside the arm is two calls, and both are named where ij1 makes them:
`doHSRGBProjection` (`:437-438`, a 24-bit hyperstack) and `projectHyperStackRois` (`:452-459`,
an overlay). Neither is this class's.

## 2. The default click asks for one group, and the difference is one line

`gd.addNumericField("Group size:", size, 0)` (`:64`) — **the default group size is the whole
stack**. A click that accepts the dialog asks for `size/size = 1` group, which is a single
full-range projection: the same pixels `Z Project...` would have produced.

`docs/wayfinder/command-effects.tsv:198` is that click on two specimens and says so:

| | pass a | pass b |
| --- | --- | --- |
| input | 64x64x17, 8-bit | 96x64x16, 16-bit |
| `img.n` | 17 → 1 | 16 → 1 |
| `img.dims` | 1,17,1 → 1,1,1 | 1,16,1 → 1,1,1 |
| `img.title` | s.tif → AVG_s.tif | s.tif → AVG_s.tif |
| `img.cal` | 1,1,**1** → 1,1,**17** | 1,1,**1** → 1,1,**16** |

The pixel depth is the whole observable difference, and it is `:29`:

```java
imp2.setCalibration(imp.getCalibration());   // :27 — installs a *copy*
Calibration cal = imp2.getCalibration();     // :28
cal.pixelDepth *= groupSize;                 // :29
```

`setCalibration` clones (`ImagePlus.java:2747`), so `cal` is the projection's own object and
the multiply lands on it alone — the source keeps its depth of 1. A projection of 17 slices
declares itself 17 pixel-units deep where `Z Project...` leaves it at 1.

## 3. A group size of 1 is not a copy — it is slice 1, alone

The smallest legal answer the dialog accepts produces **one plane**, not `n` of them, and the
reason is two arms meeting:

* `:38` makes `projectedStackSize` the whole stack, so `:39` declares the image `1 x 1 x n`.
* `doHyperStackProjection`'s `slices==1` arm (`ZProjector.java:424-427`) then swaps the
  *frames* into the slice count and collapses the frame loop to **one turn** —
  `firstFrame = lastFrame = 1`.

One turn, one projection, `startSlice = stopSlice = 1`. The output is the projection of slice 1
over itself, which for every method but SD is slice 1.

`:56`'s `setDimensions(1, n, 1)` over that one-plane stack is then a triple that does not
multiply out, and `ImagePlus.verifyDimensions` (`ImagePlus.java:1351-1363`) repairs it to
`1 x 1 x 1`. PyFiji's `set_dimensions` raises on such a triple instead of storing it — ADR 0007
makes the shape the plane source's own — so `grouped_z_projector.set_dimensions` applies
`image_stack.verify_dimensions` at the call. This row is the second caller of that
transcription and the first to reach it from a menu.

## 4. The `Valid factors:` line stops at ten, and drops the two worth having

```java
int i = 1, count = 0;
while (i <= size && count<10) {
    if (size % i == 0) { count++; factors += " "+ i +","; }
    i++;
}
```

Trial division from 1 upwards, capped at ten. A 60-slice stack has twelve divisors, so the
message reads

```
Valid factors:  1, 2, 3, 4, 5, 6, 10, 12, 15, 20,...
```

and the two it leaves out are **30 and 60** — two projections and one, which are the answers a
person asking this question is most likely to want. The ellipsis is honest and useless: it is
appended unconditionally at `:74`, so a stack with three divisors also ends in `...`.

Nothing downstream reads the string. It is display, which is why
`grouped-z-project-reference.tsv`'s `dialog` group reads it back off the widget — see §7.

Note also the double space: `"Valid factors: "` already ends in one and `:69` prepends another.

## 5. Three spellings of the command's name, in eighty-seven lines

```
:17   IJ.error("Z Project", "This command requires a stack")
:62   new GenericDialog("Z Project")
:81   IJ.error("ZProject", "Group size must divide evenly into the stack size.")
```

and none of the three is the row's label. `ZProjector` spells it a fourth way in the box it
shows over an inverting LUT (`"ZProjection"`, `ZProjector.java:151`) and a fifth in its own
stack guard (`"Stack required"` against this class's `"This command requires a stack"`).
Copying any one of them to the others would be invisible on every arm that does not fire.

`:30`'s `if (imp!=null)` is **dead**: `imp` came from `IJ.getImage()` at `:14` and has been
dereferenced at `:15`, `:20` and `:26`. Transcribed, because deleting a condition is a change
to the source; `tests/test_grouped_z_projector.py` asserts it is unreachable rather than that
it works.

## 6. The two rows of this submenu remember their method in two different places

`GroupedZProjector.method` is a `private static int` initialised to `ZProjector.AVG_METHOD`
(`:10`) that **no preference ever sees**. `ZProjector.method` is
`(int)Prefs.get("zproject.method", AVG_METHOD)`, read afresh per instance
(`ZProjector.java:27`) and written on every run of that row (`:174`).

So a session in which `Z Project...` was last used on Median still opens `Grouped Z Project...`
on Average, and vice versa — and this is why `command-effects.tsv:198`'s title is `AVG_` on a
machine whose `.zproject.method` is `1`.

`groupZProject:40`'s `new ZProjector(imp)` still *reads* the preference, in the field
initialiser, and `:41`'s `setMethod` immediately overwrites it. The read is real and the value
is discarded.

## 7. The reference: 1,857 cells, 121 cases, and a second preference question

`tools/grouped_z_project_reference.js` under `jjs -cp ij-1.54p.jar`, with no Fiji, no file
opened and no window shown. `tools/grouped_z_project_survey.py --compare` diffs PyFiji against
every cell.

```
1857 reference cells over 121 cases: 1789 compared, 1789 agree, 0 disagree, 68 gated
    gated on ZProjector.doAverageFloatProjection: 68 cell(s)
    dialog       96 cells, 0 disagree
    group      1641 cells, 0 disagree, 68 gated
    run          93 cells, 0 disagree
    statics      27 cells, 0 disagree
```

The 68 gated cells are `f32` under `AVG_METHOD` — `doAverageFloatProjection`, a fourth
precision regime `ij1/z_projector.py` has named since #39 and which is not this row's.

**`prefs.loaded` had to be split in two here**, and this is the first oracle in the tree that
needed it. Every reference in `fiji-locks.md`'s *neither* bucket records *"no preference of this
machine was read"* as `keysAfter > 0`, which works only for an oracle that never **writes** one.
This one does: `:20-22` hands a hyperstack to `ZProjector.run2`, whose `:174` sets
`zproject.method`. So the env table carries

* `prefs.loaded` — `keysBefore > 0`, *did this JVM read the machine's file*, and
* `prefs.written` — *did a case leave a key behind for the next one to read*,

and `clearForeignPrefs()` puts the table back between cases. Both are `false` and `-`.

The `dialog` group reads a real `java.awt.Dialog` back out of `java.awt.Window.getWindows()`,
AWT's own register, because `showDialog` builds its dialog as a local and disposes it. Read,
never shown: under macro options `GenericDialog.showDialog` is `dispose(); return;`
(`GenericDialog.java:1509-1512`) and no peer is realised. PyFiji has no such register, so the
survey installs a recording subclass for the length of the call — both are *"capture the object
the method built"*, and the asymmetry is in the language rather than in the measurement.

## 8. Three defects the specimens found, none of them in this class

The `f32` specimen — a 6-slice float stack carrying a quiet NaN with the payload `0x7FC0DEAD`,
both infinities and a negative zero — is the first float stack this repo has projected. The
committed `Z Project...` reference is a 16-bit import, so no cell of that engine had ever
carried a value these three rules can be told apart by.

**`np.maximum` is not `if (v > f) f = v`.** `ZProjector.MaxIntensity`'s float arm is
`if (!Float.isNaN(pixels[i]) && pixels[i]>fpixels[i])` (`:767-769`) and `MinIntensity`'s is the
bare comparison (`:803-805`) — which behave identically, because `NaN < anything` is already
false. `np.maximum` **propagates** NaN, so one NaN in a ray made the whole projected pixel NaN;
and it resolves a `±0.0` tie the other way, where a strict `>` keeps whichever the accumulator
met first. `np.copyto(f, plane, where=plane > f)` is the statement itself. This is
[#414](https://github.com/aseeber/PyFiji/issues/414)'s `find_min_and_max` finding, one class
over and found the same way.

**`ndarray.sort` canonicalises a NaN payload where `Arrays.sort(float[])` moves it.** Java's
phase 1 swaps every NaN to the end by *value*, so the bits arrive intact and survive
`(a+b)/2f`; numpy's sort answered `0x7FC00000` for a `0x7FC0DEAD` that went in. Its zero
ordering differs too — Java's last phase puts `-0.0` before `+0.0` and numpy calls them equal.
`z_projector.java_float_order` is Java's total order as an argsort key, taken only for a 32-bit
input: an 8- or 16-bit stack widened to float holds neither a NaN nor a negative zero, so the
cheap path is the correct path for every stack this repo had measured.

**`convertToByte(false)` rounds, and `do_median_projection` truncated.** `:639-640` reaches
`ByteProcessor.setPixels(0, fp)`, which is `value = fPixels[i] + 0.5f`, clamped, then
`(byte)value` (`ByteProcessor.java:1268-1278`) — round-half-up in float32 followed by a
truncating cast, the rule `make_output_plane` already carried for the other five methods. The
two agree on every median of an **odd** count, because that median is one of the samples; they
disagree on half the pixels of an even one. The `t6` specimen at group sizes 2 and 6 is where
it showed, and its 1 and 3 are why nothing earlier caught it.

And a fourth, in `ImagePlus` rather than in the engine: **`reset_display_range` used
`ndarray.min()` on a 32-bit plane**, where `FloatProcessor.findMinAndMax`
(`FloatProcessor.java:100-117`) guards each comparison with `!Float.isNaN(value)`. An image
that had been through a reset reported `nan..nan` where one that had not reported the real
range. The `f32` sum projection carries both a NaN and an infinity, and the reference says
`4.0` and `Infinity`.

## 9. A 32-bit median displays under the *source's* range, and it is one returned `this`

`doMedianProjection` builds its output as `slices[0].duplicate()` and then
`ip2 = ip2.convertToFloat()` (`:625-626`). For a **float** input `convertToFloat()` returns the
same object — so the output processor is a duplicate of a processor
`ImageStack.getProcessor` has already called `setMinAndMax` on, and `putPixelValue` clears
nothing. The projection therefore displays under the first slice's range, whatever the medians
are.

For a 16-bit input `convertToFloat` builds a *new* `FloatProcessor`, which has never been
through `setMinAndMax` and so rescans on every read — #414's finding — which is why
[#35](https://github.com/aseeber/PyFiji/issues/35) measured *"the median plane's own"* on the
team's 16-bit stack, and why that reading, stated generally in `z_projector._image`, was true of
every input this repo had until a float stack was projected.

Two lines carry it in PyFiji: `do_median_projection` sets the projection's range from the source
for a 32-bit input, and `do_hyper_stack_projection` carries the **first** sub-projection's range
onto the assembled stack when that sub-projection has one set at all — `Lut.is_set` is ij1's
`minMaxSet`, and `:442`'s `new ImagePlus(title, stack)` reads its range off
`stack.getProcessor(1)`.

## 10. Verification

```
.venv/Scripts/python.exe tools/grouped_z_project_survey.py --write-synth
.venv/Scripts/python.exe tools/grouped_z_project_survey.py --measure
.venv/Scripts/python.exe tools/grouped_z_project_survey.py --compare
.venv/Scripts/python.exe -m pytest tests/test_grouped_z_projector.py tests/test_zproject.py
.venv/Scripts/python.exe .claude/ralph/destination_check.py 368
```

`--compare` is 1,789 compared, 0 disagree, 68 gated. The destination check reports the row
discharged. Read every figure in this document off those commands rather than off this
document: each one is a number a run produces, and a sentence is never the thing that last
produced it.
