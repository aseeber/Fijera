# `Image ▸ Stacks ▸ Reslice [/]...` — the row runs, and three of ij1's statements do not do what they look like

[#386](https://github.com/aseeber/PyFiji/issues/386). `ij.plugin.Slicer`, 764 lines, one row,
and it is the largest remaining backlog row whose product is **pixels** rather than a window.
It runs: 1,256 reference cells over 47 clicks, 1,256 agree, 0 disagree, **0 gated**.

Everything below is measured. `tools/slicer_reference.js` is ij1 measuring itself under
`jjs -cp ij-1.54p.jar` with no Fiji running and no preferences loaded;
`docs/wayfinder/reslice-reference.tsv` and `-env.tsv` are what it wrote;
`tools/slicer_survey.py --compare` diffs PyFiji against it cell by cell, and
`tests/test_slicer.py` is the suite. `src/pyfiji/ij1/slicer.py` is the module.

Three of the findings are **defects in ij1 that a faithful port has to reproduce**, and the
first of them decides what every click of this row produces.

## 1. `&&` binds tighter than `||`, and that is how a Reslice samples

`Slicer.java:481` is the statement the whole row turns on:

```java
boolean ortho = (int)x1==x1&&(int)y1==y1&&x1==x2||y1==y2;
```

There are no parentheses, so Java reads it as

```java
((int)x1==x1 && (int)y1==y1 && x1==x2) || (y1==y2)
```

— three conjuncts guarding the **vertical** cut and a bare disjunct admitting every
**horizontal** one. `resliceRectOrLine:446` steps `y1` and `y2` by the same `yInc`, so
`y1==y2` stays true for every output slice of a *Top* or *Bottom* reslice however fractional
the spacing, and the whole family goes to `getOrthoLine` — which casts both coordinates to
`int` and gathers stored pixels. *Left* and *Right* have `x1==x2` instead and therefore need
the first two conjuncts, so the moment `outputZSpacing` is not an integer the coordinate goes
fractional and the arm flips to `getLine`, which interpolates.

**The same output spacing is nearest neighbour from the top and bilinear from the left.** The
reference measures it as a cell rather than leaving it to be inferred — `out.p1eq2` is whether
output slices 1 and 2 hold the same pixels:

| specimen | options | `out.n` | `out.p1eq2` |
| --- | --- | --- | --- |
| `z8` | `(none)` | 5 | false |
| `z8` | `start=Left` | 6 | false |
| `z8` | `output=0.5` | 10 | **true** |
| `z8` | `output=0.5 start=Left` | 12 | **false** |

At spacing 1 both starts answer `false`, which is what says the pair is about the spacing and
not about the axis: from the top at half spacing every source row comes out twice, and from
the left at half spacing every other column is a new number.

`ij1/slicer._is_ortho` is that expression as its own function, which is the one seam this
module adds to ij1's shape — a decision spelled inside a loop that also writes a plane cannot
be mutated on its own. Replacing it with the reading a person supplies from the layout,
`((int)x1==x1 && (int)y1==y1) && (x1==x2 || y1==y2)`, moves **6 cells**: the two `output=0.5`
Top cuts and nothing else, because every click whose spacing is an integer agrees under both.

## 2. `resliceTimeLapseHyperstack` copies slice 1 into every frame

`Slicer.java:247-251`:

```java
for (int t=1; t<=frames2; t++) {
    imp.setPositionWithoutUpdate(c, z, t);
    int n2 = imp2.getStackIndex(c, z, t);
    stack2.setPixels(tmp2Stack.getPixels(z), n2);          // :250
}
```

`z` is the local pinned at **1** by `:230` and never written again, so the subscript is
constant while the destination index walks. The sibling method forty lines above has the same
statement with `z` as its **own** loop variable (`:205`, `:208`) and is correct.

So `Image ▸ Stacks ▸ Reslice` on a time-lapse hyperstack — `nSlices==1` and `nFrames>1`, which
is what `:178-179` routes here — produces a stack whose frames are all identical. The reslice
computes four distinct output slices per channel and throws three of them away. Measured on
`tlap` (2 channels × 1 z × 4 t): eight output planes, **two** distinct pictures.

Transcribed rather than repaired, with a comment at the statement. This port's contract is
that a click answers what ij1's click answers; writing `getPixels(t)` here would be the first
place PyFiji is right and ij1 is wrong without saying so.

## 3. `getOutputStackSize` assigns `width` twice and `height` never

`Slicer.java:736-740`:

```java
if (roi!=null) {
    Rectangle r = roi.getBounds();
    width = r.width;
    width = r.height;                                      // :739
}
```

So the megabyte estimate at `:745` is the selection's **height** times the **image's** height
times the stack depth. It is reached on every click: `showDialog:303` bakes its answer into the
*Output size:* message before the dialog is shown.

Every pixel specimen in this table answers 0 for it, because `:754` rounds to megabytes — which
is exactly the value that cannot tell the dead store from a repair. The `size` group therefore
drives it on zero-filled images of a real size, 1024×768×16, with a selection that is
deliberately wider than it is tall:

| roi | honest | ij1 |
| --- | --- | --- |
| none | 12 | 12 |
| 700×500 | 5 | **6** |

A mutant that repairs the store moves **7** of the 18 `size` cells.

## 4. The bound that excludes column zero, and the one selection that can see it

`getOrthoLine:654-655`:

```java
} else if (checkBounds)
    data[i] = x1>0&&x1<width&&y1>0&&y1<height?ip.getf(x1,y1):0;
```

`x1>0`, not `x1>=0` — so whenever `checkBounds` is on, the first row or column of the profile
reads as zero rather than as a pixel.

**Almost nothing can reach it.** `checkBounds` is true only when one of the four coordinates
leaves `[0,w]`/`[0,h]`, and for a rectangle the only way that happens is *Bottom*'s or
*Right*'s last step, which pushes the *fixed* coordinate to −1 and zeroes the whole line under
either bound. The one shape that arms the test while the coordinate it **scans** still starts
at zero is a line selection running off the image: `vlong`, `new Line(2, 0, 2, 7)` on a 6×5
specimen. Relaxing the bound to `x1>=0` moves exactly **1** cell, that case's `out.md5`, which
is why it is in the table.

## 5. An RGB reslice comes out transparent

The profile is a `float[]` whatever the pixel type, so an RGB sample has to travel through one.
`getLine:626-628` and `getOrthoLine:651-653` pack it with
`Float.intBitsToFloat(rgbPixel&0xffffff)` — the alpha byte masked off — and `putRow:517-518`
unpacks it with `Float.floatToIntBits` straight into `ColorProcessor.putPixel`, which stores the
int it is handed (`ColorProcessor.java:378-381`) rather than re-forcing `0xff000000`.

So every pixel a Reslice of an RGB stack produces has an alpha of `0x00`. The masked value is at
most `0x00ffffff`, whose exponent field is zero — a subnormal, never a NaN — so
`floatToIntBits`' NaN canonicalisation is unreachable on this path and the round trip is exact.

## 6. One preference bit, and its whole user interface is this dialog

`Prefs.avoidResliceInterpolation` is bit 29 of `prefs.options`. Grepping the pinned 1.54p tree
for the field finds exactly **two** sites outside `Prefs.java`, and both are `ij.plugin.Slicer`:
`:29` reads it into the `nointerpolate` field initialiser and `:328` writes it back from the
*Avoid interpolation* checkbox. No `Edit ▸ Options` dialog owns it. It is the only entry in
`ij1/prefs.py`'s bit table of which that is true.

**Its declared default and its shipped default disagree, and the difference decides an
oracle.** `Prefs.java:142` is a bare `public static boolean` — Java's `false` — and
`loadOptions` is its only writer, so a JVM that never loaded a preferences file answers false
while bit 29 *is* in ij1's own `defaultOptions` (`:552`) and `prefs-reference.txt:16` measures
the team's as true. `prefs.bit` on PyFiji's side answers the shipped word.

That is a difference between what each side was **asked**, not between the two ports, so the
reference plants the static per case and records the unloaded value in the env table as
`avoidResliceInterpolation.unloaded`. The `statics` group compares the question both sides can
answer — whether `:29` tracks the bit, with the bit planted each way.

It reaches no measured cell for a third reason: `showDialog:280` forces `nointerpolate = false`
on every click with macro options in force, which is every cell here and every cell of
`command-effects.tsv:185`. The preference decides a **human** click and nothing else.

## 7. Two roundings of the same four numbers, four lines apart

A `Line`'s endpoints exist twice in ij1. `Line.java:362` is

```java
x1=(int)x1d; y1=(int)y1d; x2=(int)x2d; y2=(int)y2d;
```

— truncation toward zero — and `Roi.setIntBounds` (`Roi.java:532-536`), called from the same
method nine lines earlier, is

```java
x = (int)Math.floor(bounds.x + 0.5);
width = (int)Math.floor(bounds.x + bounds.width + 1.5) - x;
```

— round-half-up, and a whole pixel wider than the span, *"for PointRois & open lines, ensure
the 'draw' area is enclosed"*. So a horizontal line from (1,1) to (5,1) reports endpoints
`1,1,5,1` and a bounding box of `1,1,5,1` where the naive box is `1,1,4,0`.

`Slicer` reads both: the truncated endpoints at `:350-353` and `:408-411`, the box at `:737`
and `:593`. ADR 0007 keeps one `Roi` class with no `Line` subclass, so PyFiji stores the box
and derives nothing; `roi.line_ends` is the endpoint door and `slicer._line_int` is the
truncation, applied at each site rather than once in a constructor. The survey's `make_roi`
writes ij1's box out in `_line_box`, with the citation.

**`scale_dialog.RAW_LENGTH_ABSENT` is wider than its subject.** Its sentence says there is *"no
Line subclass to hold x1,y1,x2,y2 and no method to measure between them"*; `roi.line_ends`
(`roi.py:1329-1341`) hands back exactly those four numbers, so the hypotenuse is available and
what is absent is the **name**. `Slicer.saveLineInfo` computes it inline. Recorded here rather
than narrowed, because narrowing it would move a row that is not this ticket's.

## 8. The human click stops in `GenericDialog`, above everything this module refuses

`showDialog:297-303` adds a two-column message at a left inset of 32 above two one-column
widgets, and that is the shape `generic_dialog.GenericDialog.layout` refuses by name:
*"GridBagLayout's column-growth pass is not transcribed because no measured ij1 dialog reaches
it"*. This dialog reaches it.

So the `!macroRunning` arm of this row is answered by an absence that belongs to
`generic_dialog` and not to `slicer`, **one statement above** `:314`'s `showDialog()` and well
above `drawLine`. `tests/test_slicer.py` asserts it over three font measurers, including one
that returns zero for every string, so the claim is about the dialog's shape rather than about
this machine's metrics.

`ij1/slicer.py`'s own three sentences sit behind that: `PREVIEW_ABSENT` (the `Graphics2D`
preview stripe, raised where `drawLine:667` asks the canvas for a graphics context),
`LISTENER_ABSENT` (the AWT listeners, a comment rather than a raise because not registering
them cannot move a pixel — `:321` puts the saved line selection back over `makePolygon`'s
preview before `reslice` runs) and `MEMORY_DIVERGENCE` (`IJ.maxMemory` is a JVM heap in ij1 and
this machine's installed memory here, inside a string nothing reads back).

## 9. `slice=` means two different things and `input=` decides which

`showDialog:276-278`:

```java
if (macroOptions.indexOf("input=")!=-1)
    macroOptions = macroOptions.replaceAll("slice=", "slice_count=");
macroOptions = macroOptions.replaceAll("slice=", "output=");
```

Two rewrites of one key, in an order that matters: the first consumes it when `input=` is
present, so the second finds nothing left to rename. A recording made before the *Input
spacing* field was removed therefore means a slice **count** beside `input=` and an output
**spacing** without it. Measured on an oblique line, same key, same value:

    run("Reslice [/]...", "slice=4")           -> 1 output slice
    run("Reslice [/]...", "slice=4 input=1")   -> 4 output slices

## 10. `getInterpolatedPixel` is the wrong method for RGB, and `Slicer` knows it

`ColorProcessor` overrides the public `getInterpolatedPixel` with **nearest neighbour** —
`(int)(x+0.5)`, clamped to the edges, then `getPixelValue` (`ColorProcessor.java:359-366`) —
and keeps its bilinear behind `getInterpolatedRGBPixel`. `Slicer`'s three-way fork
(`getLine:624-630`, `getIrregularProfile:557-563`) asks for the second by name for its `rgb`
arm, which is a decision rather than a spelling.

This ticket added the three gathers to `ij1/image_processor.py`:
`get_interpolated_pixel` (the four public overrides' non-`BICUBIC` arm, with the asymmetric
clamp to `width-1.001`), `get_interpolated_rgb_pixel`, and `get_interpolated_value` — which is
`final` in ij1, samples `getPixelValue` rather than the stored number, returns **0.0** outside
the image instead of clamping, and runs a one-pixel edge band through `getInterpolatedEdgeValue`,
whose `getEdgeValue` clamps the *index*. Only `Slicer` reaches the last two in the pinned tree,
and only on 32-bit and RGB stacks respectively.

`ColorProcessor.getPixelValue`'s javadoc says `g=(r+g+b)/3` and its statement is
`r*rWeight + g*gWeight + b*bWeight` over three `1d/3d` statics — three divisions and two
additions where the comment promises one division, which are not the same `double`.
Transcribed as the statement.

## 11. What this row waits on

Nothing, on the measured path. `ij1/slicer.py` holds **one** `raise NotTranscribed` and
`run:437-438` skips it on every click with macro options in force, so `--compare` reports 0
gated cells — the first survey in this family of which that is true.

The two committed readings of this row agree with the port from opposite directions. The
purpose-built reference is 47 `jjs` clicks on small synthetic specimens; `command-effects.tsv:185`
is one click on a **running Fiji**, through a real menu, on a 64×64×17 8-bit image and a
96×64×16 16-bit one, both selected `32,32,16,16` — and it recorded `img.w=16; img.h=17;
img.n=16` and `16/16/16`. `tests/test_slicer.py` reproduces both geometries.

## 12. Verification

    .venv/Scripts/python.exe tools/slicer_survey.py --write-synth
    .venv/Scripts/python.exe tools/slicer_survey.py --measure
    .venv/Scripts/python.exe tools/slicer_survey.py --compare
    .venv/Scripts/python.exe -m pytest tests/test_slicer.py
    .venv/Scripts/python.exe .claude/ralph/destination_check.py 386

```
1256 reference cells over 47 clicks: 1256 compared, 1256 agree, 0 disagree, 0 gated
    reslice     663 cells, 0 disagree
    size         18 cells, 0 disagree
    source      564 cells, 0 disagree
    statics      11 cells, 0 disagree
```
