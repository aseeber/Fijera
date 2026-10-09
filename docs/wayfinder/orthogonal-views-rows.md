# `Image > Stacks > Orthogonal Views`, whose seven listeners are the row

[1 unbuilt row backed by ij.plugin.Orthogonal_Views, in Image >
Stacks](https://github.com/aseeber/PyFiji/issues/375). One class at all tiers is ADR 0014's
ticket unit where the class **measures**, and this one does: `command-effects.tsv:186` is a
specimen-dependent cell, so the row owed a purpose-built reference and
`docs/wayfinder/orthogonal-views-reference.tsv` is it — **6,080 of 6,080 comparable cells
agree over 6,656, 576 gated over three named reasons.**

| row | class | verdict | what it waits on |
|---|---|---|---|
| `Orthogonal Views` | `ij.plugin.Orthogonal_Views` | **NeedsMechanism** | `a listener registry`, seven of them at one statement |

## 1. The row *is* its listeners, and that is the class's own first sentence

ij1's javadoc opens

> This plugin projects **dynamically** orthogonal XZ and YZ views of a stack.

and the dynamism is `addListeners:168-177`, eight statements that hand one object to **seven**
registries:

    canvas.addMouseListener(this);          canvas.addMouseMotionListener(this);
    canvas.addKeyListener(this);            win.addWindowListener(this);
    win.addMouseWheelListener(this);        win.addFocusListener(this);
    ImagePlus.addImageListener(this);       Executer.addCommandListener(this);

The class declares **eleven** interfaces for them — `MouseListener`, `MouseMotionListener`,
`KeyListener`, `ActionListener`, `ImageListener`, `WindowListener`, `AdjustmentListener`,
`MouseWheelListener`, `FocusListener`, `CommandListener` and `Runnable` (`:21-22`) — and the
eleventh is there because `exec` runs on a thread of its own that `update()`'s `notify()`
wakes. `run:126-129` starts that thread, waits 100 ms and notifies it; **the click returns
before a single pixel has been read**, which is why `command-effects.tsv:186` recorded 115 ms
on specimen a where the projection itself is microseconds.

PyFiji publishes no ij1 event at all — `ij1/event_listener.py`'s sentence is the declaration,
and `ij1/executer.py:85` says of the `CommandListener` chain that *each would be a lie if
stubbed*. So the row is `NeedsMechanism` on **`a listener registry`**, and `Monitor Events...`
is no longer that name's only label: the mechanism queue goes 1 → 2 there.

**The position of the refusal is a fact about `addListeners` and not about the window.**
`:108-109` are `imp.getWindow()` and `win.getCanvas()`, and PyFiji has both — `ij1/
image_window.py:817` and `ij1/image_canvas.py:204` are real classes with real methods. A row
filed under the wrong statement is a row whose mechanism gets paid without freeing it, which is
`scale-bar-rows.md`'s finding about the five labels that named two widgets.

## 2. A running Fiji, a `jjs` oracle and this port on the same four facts

`command-effects.tsv:186` was taken with **both** locks held and a human at the keyboard,
months earlier. Its after-side, on the two ADR 0014 specimens:

| | specimen a, `64x64x17:8bit` | specimen b, `96x64x16:16bit` |
|---|---|---|
| `titles` | `second\|s.tif\|YZ 32\|XZ 32` | `second\|s.tif\|YZ 48\|XZ 32` |
| `img.w` | `17` | `16` |
| `img.ovl` | `1;9:0,0,17,64` | `1;9:0,0,16,64` |

All three come back out of this port. The titles are `updateViews:258`/`:283`'s
`"XZ "+p.y` and `"YZ "+p.x` at the crosshair `run:117` puts at the source rectangle's centre —
`(32,32)` and `(48,32)` — and the two windows land in `updateViews`' own order, YZ before XZ
(`:291` before `:303`). The width is the stack's **depth**, for the reason §3 is about. The
overlay is one `ShapeRoi` (type 9 is `Roi.COMPOSITE`) whose box is the whole image, because the
cross spans it.

That is #407's check for the third landing running — a rung-3 instrument reproducing a rung-1
cell — and this time on the thing a user sees without measuring anything.

## 3. Two ratios are hard-coded to 1.0, with the live expression commented out beside them

`createProcessors:362-363` is

    double arat=1.0;//az/ax;
    double brat=1.0;//az/ay;

so `za` and `zb` are the stack's depth whatever the calibration says, and the two blank
processors a `pixelDepth` of 2.5 produces are the same size as a `pixelDepth` of 1's. The
calibration reaches a dimension exactly once, at `updateViews:252` and `:269`:

    int height2 = (int)Math.round(fp1.getHeight()*az);
    if (height2<1) height2=1;

Measured over all eight specimens: `a` is 17 rows and does not resample at all, `calz` is 55,
`deep` is 500, `thin` is **1** — `round(11*0.02)` is 0 and `:253`'s floor catches it — and
`aniso` is 39.

**The other half of each test compares a dimension with itself.** `:251` is
`int width2 = fp1.getWidth()`, and `:254` then asks `width2!=fp1.getWidth()`; the YZ half at
`:269-271` is the mirror, scaling the width and testing the height against itself. So on an
uncalibrated stack both tests take the `else` and no resample happens, which is five of the
eight specimens and both of ADR 0014's.

## 4. `setPixels` keeps the processor's shape, so the crossed fork transposes

All three builders allocate a **one-dimensional** array of exactly `width*height` and hand it
to `setPixels`. ij1's processors keep their declared dimensions and reinterpret the array
against them.

`createProcessors` shapes `fp2` as `(height, zb)` under `rotateYZ` and `(zb, height)`
otherwise, and `updateYZView` and `updateZYView` both write `ds*height` values **whichever
shape they are handed**. So driving `updateZYView` against the rotated processor produces a
transposed projection rather than an error: 64 cells of the reference's `zy` group are exactly
that, and `fp2.w` on the crossed arm equals `fp2.h` on the straight one for every specimen.

No click reaches it — `updateViews:264-267` picks the builder off the same flag
`createProcessors` shaped the processor off — and it is measured because a reader asking
whether the two forks can disagree should find an answer rather than an argument.
`orthogonal_views._set_pixels` is the one line in this port where the reshape is written down,
and it was found the way this sort of thing is found: the first draft built a
`(height, ds)` array directly and 176 cells went red.

## 5. The flipped crosshair is computed off `z` and not off `z-1`

`updateCrosses:788-791`:

    int z=imp.getNSlices();
    int zlice=imp.getSlice()-1;
    int zcoord=(int)Math.round(arat*zlice);
    if (flipXZ) zcoord = (int)Math.round(arat*(z-zlice));

`zlice` is zero-based and `z` is the count, so the two arms are **not** reflections of each
other. On specimen a's 17-slice stack, measured off the `ShapeRoi` each arm produced:

| slice | unflipped `zcoord` | flipped `zcoord` |
|---|---|---|
| 1 | 0 | **17** |
| 8 | 7 | 10 |

The XZ view is 17 rows tall, so row 17 is one past its bottom: the flipped cross on slice 1 is
drawn at a coordinate the image does not have. Nothing crashes — an overlay is clipped to the
canvas — and `docs/agents/measuring.md`'s *"a filter in the walk becomes a silence in the
output"* is the reason it is recorded rather than described: the cell is there, and a reader
who expects a reflection finds the off-by-one instead of assuming it away.

**And the unrotated YZ arm throws the flip away.** `:805` is
`zcoord=(int)Math.round(arat*zlice)` — recomputed from the *unflipped* formula whatever
`flipXZ` says — so a flipped ZY view draws its crosshair where an unflipped one would, and the
flip reaches the XZ image alone. The `rotateYZ` arm does not have that: `:798-802` recomputes
on both polarities, off **`brat`**, which is the only place `ay = pixelHeight/pixelWidth`
reaches a coordinate in this class. `aniso` is the one specimen where `brat` and `arat` part.

## 6. The second mechanism, named here rather than in the refusal

`setOverlay:777` is

    Roi roi = new ShapeRoi(path);

and PyFiji had no `ij.gui.ShapeRoi` when this was written — the same absent selection class
`ij1/grid.py` refused `Grid...` at and `duplicator.crop_roi` names for its edge clip. This
row reaches it **three times per redraw**, once per image.

It was deliberately kept out of `NOT_TRANSCRIBED_SENTENCE`. `command_survey.mechanism_named`
returns the **first** `MECHANISM_NAMES` entry a sentence matches, so a sentence naming both
would have filed this row under whichever sat higher in that tuple and made the queue's count
a count of something else. The queue's number is *labels a mechanism turns green the day it
lands*, and landing `ShapeRoi` alone would have turned this row green on nothing.

> **[#548](https://github.com/aseeber/PyFiji/issues/548) landed `ShapeRoi` alone and this row
> did not move**, which is that argument discharged rather than merely stated. `Grid...` was
> the only label on the name, it ran, `ij.gui.ShapeRoi` retired from `MECHANISM_NAMES` and
> from `mechanism_reach.SITES`, and this row's queue position is exactly where it was. So
> the second mechanism is **paid**: `shape_roi.new` is `setOverlay:777`'s constructor, and
> what `addListeners:168-177` waits on is the whole of what this label waits on.

What that costs is stated rather than hidden, and `text-window.md`'s corrected rule is the
form: **a mechanism group's size is an upper bound, and a fall is the number of its sentences
that name the class and nothing else.** This sentence does not. When `a listener registry` is
paid, this row moves down its own class by six hundred lines to `:777` and stays in the
backlog; `Monitor Events...`, the entry's other label, leaves.

## 7. What the instrument could reach, and the one statement that ends every `views` case

`run` is never called by the oracle: `:109` reads a canvas off a window that does not exist, so
it would throw one statement *before* the refusal this table is about. Every case builds the
instance by reflection and sets the fields `run:82-119` would have set, then invokes the
methods by name — `docs/agents/measuring.md`'s rule about measuring a method rather than a
reconstruction of it.

`updateViews` is the exception and is driven whole, into a throw the table asked for. `:291` is
`yz_image.show()`; `IJ.macroRunning` is set **true** by reflection for the length of the sweep,
so `ImagePlus.show:496` takes ij1's own no-window arm (`IJ.isMacro() && ij==null`) and returns
having registered a temp current image and nothing else. `:293`'s `ic.addKeyListener(this)`
then throws a `NullPointerException`, because `getCanvas()` reads `win` and `win` is still
null.

That boundary is one statement past the row's whole product: both `setProcessor` calls
(`:258`/`:261`, `:283`/`:286`) and `calibrate()` (`:289`) are above it. 64 `RAISED` rows say
so, one per `views` case, and `--measure` refuses the reference on any `THREW`.

**The cause and not the wrapper.** Every method is invoked by reflection, so a throw arrives as
`java.lang.reflect.InvocationTargetException` — a fact about the instrument, not about ij1.
The oracle unwraps it; the first run of this table recorded 64 rows naming the wrapper, which
is #90's hazard in `docs/agents/measuring.md` arriving one door over.

## 8. The instrument's own defect, and the two readings that disagreed

The first run recorded `zlice` **0** on all 256 cross cases while the `status` cell of the same
row read `z=7`. Two readings of one image, disagreeing, and the `status` one was right.

`ImagePlus.setCurrentSlice:1823-1829` reads the **field** `nSlices` to decide which of
`position[]` to update, and that field is **1** on a freshly built stack until `getNSlices()`
runs `verifyDimensions`. So a `setSlice` taken before the first getter moves `currentSlice` and
leaves `position[1]` at 1 — and `getSlice()` returns `position[1]` (`:1835-1837`) where
`getLocationAsString:2836` takes `getCurrentSlice()` on the non-hyperstack arm. Hence the two
answers.

A click is never in that state: `arrangeWindows:342-346` is `imp.setSlice(imp.getNSlices()/2)`
and Java evaluates the argument first. The oracle now makes that evaluation explicitly, with
the citation, and the generalisation is worth keeping: **a lazily-verified field is a
precondition that a real call path happens to satisfy, so an instrument that skips the call
path has to satisfy it on purpose.** Recording two independent witnesses of the slice is what
made it visible at all — `docs/agents/measuring.md`'s *"sample a change with a control"*, and
the second-witness rule #61 found by recording `isResizable()` beside `getIconImage()`.

## 9. `1.2/0.4` is not 3

`run:101-103` is `ax=1.0; ay=caly/calx; az=calz/calx`, and those three statements are
unreachable under `jjs` for §7's reason — so the reference carries `az` as an **input column**
of every row rather than as a cell, and the check that PyFiji's own division agrees with it is
a transcription check, named as one in the test's own function name.

It is worth making. `aniso` is `pixelDepth=1.2`, `pixelWidth=0.4`, and in IEEE-754 double the
quotient is **2.9999999999999996**. `Math.round(13*az)` is therefore computed off a number a
reader would have written down as an integer, and a transcription that simplified the ratio
would have been green on the other seven specimens. It is the same shape as `lut-editor-rows.md`
§9's single-precision ramp, arrived at from the other end: there the witness had to be searched
for, here the specimen set already had it and the risk was that nobody would look.

`calibrate:190-206` then divides it back — `o_depth/az` is
`pixelDepth/(pixelDepth/pixelWidth)` — which is not an identity Java guarantees. Measured on all
eight: it comes back exactly, including on `aniso`.

## 10. What `--compare` scores, and what it does not

**6,080 comparable cells, 6,080 agree, 0 differ; 576 gated over three reasons**, across eight
groups and eight specimens at four arms.

| gated field | reason |
|---|---|
| `xy.ovl`, `xz.ovl`, `yz.ovl` | `ij.gui.ShapeRoi` — §6 |
| `status` | `ImagePlus.getLocationAsString:2823-2842`, which this port has no spelling of |
| `exception` | the oracle's own boundary — §7 |

The three `*.ovl` cells are gated and the crosses in them are **not**: `ShapeRoi(Shape)` keeps
`AffineTransform.translate(-x,-y)` of the path it was handed, and every cross starts at the
origin, so `getShape()` hands the path back unchanged. That is the whole reason the reference
reads the shape as well as the box — the box is `(0,0,w,h)` on all three images and every arm,
and says nothing at all about where the cross went.

## 11. The two preferences no dialog in this port can write

`:39-40` are field initialisers, `Prefs.rotateYZ` and `Prefs.flipXZ`, so a click reads them
before `run` starts. PyFiji has neither key, and the dialog that writes them —
`Edit ▸ Options ▸ DICOM...` (`Options.java:204-222`) — is already named absent at
`ij1/options.py:109-110`, in a sentence that has said *"read by DICOM.run and
Orthogonal_Views"* since before this row had a module.

Rather than assume the pair, the env table records what ij1 itself reports with no preferences
file loaded: both **false**. And the reference drives all four arms of the two flags on every
specimen regardless, so the two a DICOM dialog would turn on are measured before anything in
this port can reach them.
