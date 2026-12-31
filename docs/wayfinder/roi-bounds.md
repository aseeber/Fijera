# `TextRoi` and `Arrow` bounds: the numbers AWT decides, not the file

#60. `File ▸ Open Samples` goes from **34 rows open and 2 refusing to 36 and 0** — the
submenu closes — and the two rows that were left carried an overlay whose boxes ij1
recomputes *after* `RoiDecoder` has read them.

The whole ticket rests on one measurement, `tools/roi_bounds_reference.js`, which drives ij1's
own `RoiDecoder`, `TextRoi` and `Arrow` under `jjs` with `ij-1.54p.jar` on the classpath.
**No Fiji was launched** — `IJ_Prefs.txt` is byte-identical, and nothing on this path can
reach `Prefs.savePreferences`, which has two call sites and neither is on it.

| asset | what it is |
| --- | --- |
| `roi-bounds-overlay.tsv` | 14 ROIs, both rows, with the runtime **class** as its own column |
| `roi-bounds-arrows.tsv` | **4620** `Arrow.getBounds` answers across the whole parameter space |
| `roi-bounds-metrics.tsv` | `FontMetrics`' four vertical numbers per (style, size, antialiasing), plus a digest of that row's advances |
| `roi-bounds-strings.tsv` | each ROI's own text lines, both widths, at all three antialiasing settings |
| `src/pyfiji/ij1/font_advances.txt` | the shipped table — 224 advances × 19 sizes × 2 styles |

`tools/roi_bounds_survey.py --check` reads all of it back with no Fiji and no JRE.

## 1. `img.ovl` is lossy in exactly the place that matters

`ovlStr` emits `size` then `type:x,y,w,h` per ROI (`tools/command_effects.js:820-829`), and
`getType()` is **inherited**:

* `TextRoi extends Roi`, and a plain `Roi` *is* `RECTANGLE`, so a text box reports **`0`**;
* `Arrow extends Line`, so an arrow reports **`5`**.

So four classes come out as three numbers, and #54 read both rows off the cell and got both
wrong — calling `HeLa Cells (48-bit RGB)`'s single ROI *"type 0 = `RECTANGLE`, the simplest
case there is"*, and `Image with Overlay`'s thirteen *"every one type 4 = `TRACED_ROI`"*.
Neither reading was careless; **the asset cannot express the fact.**

That is why `roi-bounds-overlay.tsv` carries `class` beside `type`, and it is the general
lesson worth carrying forward: **before scoping work off a reference cell, ask what the cell
cannot say.** `docs/agents/measuring.md` records the same failure in the other direction — a
filter in a sweep becoming a silence in the output — and the fix is the same shape, which is
to name the omission where the asset is *consumed*.

The arithmetic is what settles it rather than the class name. `HeLa Cells`' ROI is
`370,490,`**`300`**`,`**`19`** in the file and `370,490,`**`271`**`,`**`21`** in the cell:
same origin, different size, so something re-measured it between the bytes and the screen.

## 2. `TextRoi`: the vertical axis was already built, the horizontal one is a table

`updateBounds` (`TextRoi.java:489-504`) is two terms.

**Height** is `nLines * metrics.getHeight() + 2`, and `fonts.java_font_metrics` has computed
`getHeight()` exactly since #18 — from two `hhea` triples and `FontDesignMetrics`' 0.95
rounding, with no table. All five text ROIs fall out of it with nothing new:

| row | font | lines | `getHeight()` | height |
| --- | --- | --- | --- | --- |
| `HeLa Cells` | SansSerif PLAIN 14 | 1 | 19 | 21 |
| `Image with Overlay` ROI 4 | SansSerif PLAIN 18 | 3 | 24 | 74 |
| ROI 5 | SansSerif PLAIN 60 | 1 | 77 | 79 |
| ROI 10 | SansSerif **BOLD** 14 | 1 | 19 | 21 |
| ROI 12 | SansSerif **BOLD** 14 | 3 | 19 | 59 |

BOLD was new: #18 measured PLAIN only, and the claim that a style change moves no vertical
metric was untested until this reference. It holds at all 19 sizes, because `metrics_em`
merges `hhea` triples and Symbol's ascent wins in both styles.

**Width** is `max(stringWidth(line)) + 2`, and that needed measuring. Java2D grid-fits an
advance through the face's own hinting bytecode, so `round(hmtx * size / unitsPerEm)` — the
model the *vertical* metrics do follow — is wrong for 10 to 64 of 224 characters at every
size in both styles:

```
size:      9  10  11  12  13  14  15  16  17  18  19  20  24  30  40  48  60
PLAIN:    40  10  64  23  30  31  47  47  42  28  51  29  39  44  36  26  21
BOLD:     55   9  44  42  28  33  28  17  31  24  28  25  17  19  31  17  15
                        (characters out of 224 the linear model gets wrong)
```

and the error does not shrink with size — `"!"` at 40 px is 14 where linear says 11. The
sharpest way to say it without a font file: **the advance is not monotone in the size.** `I`
in PLAIN is 5 px at a 17 px em and 4 px at 18; `M` is 9 at 10 and 8 at 11. There are 34 such
inversions across the printable ASCII range, and no scaling of one number produces one.

So `font_advances.txt` ships beside `dicom_dictionary.txt`, for the same reason: `src/` needs
it at run time. It is one copy — the evidence file carries a **digest** rather than a second
copy, so the two cannot disagree silently.

**A size or style not in the table refuses by name** and the message says which probe to run.
Interpolating would be inventing a number Fiji can disagree with.

### The antialiasing setting is load-bearing and turned out inert

`updateBounds` calls `Java2.setAntialiasedText(g, getAntiAlias())` before asking for the
metrics, and `ij/util/Java2.java:26` sets **`VALUE_TEXT_ANTIALIAS_LCD_HRGB`**, not `_ON`.
That goes into the `FontRenderContext` the advances are fitted against, so it *could* have
moved every number here. Measured across all three settings at 38 style/size pairs: it moves
**none**. Recorded rather than dropped, because the reason it is inert is a property of this
JDK — a future one that fits LCD advances differently fails the check rather than moving one
ROI's width.

The constant is **driven, not read**: the probe calls `Java2.setAntialiasedText` on a real
`Graphics` and reads the hint back off it (`roi-bounds-env.tsv`).

## 3. `Arrow`: the box is a `BasicStroke`'s, and one pixel of it is a float32 accident

`Arrow.getBounds` (`:287-292`) returns `getShapeRoi().getBounds()`, and that is three steps:
`getPath()` → `BasicStroke(w, CAP_BUTT, JOIN_MITER).createStrokedShape` →
`ShapeRoi(path).or(ShapeRoi(stroked))`. Only the box survives. The original
investigation used OpenJDK 8's Pisces renderer (`sun.java2d.pisces.Stroker`)
to understand the joins. Those historical Git commits still need provenance
review by the owner before the repository goes public.

The replacement in `ij1/arrow.py` derives the envelope independently from planar
geometry and the public [Java 2D BasicStroke specification](https://docs.oracle.com/javase/8/docs/api/java/awt/BasicStroke.html).
Offset both ends of each nonzero segment by half the width along each normal.
Those four corners account for the butt caps. At a join, the sign of the
determinant of the incoming and outgoing vectors `u` and `v` selects the outside
offsets `a` and `b`, measured from the vertex. Solving `a + t u = b + s v` gives
`t = det(b − a, v) / det(u, v)`. Parallel lines add no corner. Keep the
intersection only within ten half-widths of the vertex.

*One outer miter per turn.* In the original sweep, emitting both symmetric intersections
passed 3889 of 4620 cases. The wrong side sits inside the shape for a *shallow* join and
changes no bound. It fails wherever the arrowhead is sharp. At the tip of a size-3 head on
a 15 px shaft it lands 3 px outside the true box.

*The extra pixel is a float32 round trip, not geometry.* An arrow pointing **east** and the
same arrow pointing **west** have the same shape and the same real extent, and ij1 gives them
widths that differ by one:

```
Area(path) ∪ Area(stroked)   spans x in [99.91619133974878, 200.0]
its own getBounds()                        x=99  width=101
ij1's Arrow.getBounds()                    x=99  width=102
```

`ShapeRoi.unaryOp` (`ShapeRoi.java:216-239`) takes the union's `getBounds()` for the
**origin**, then re-derives the **size** from the shape after a round trip that loses
precision — `setShape(new GeneralPath(...))`, and `GeneralPath` is `Path2D.Float`.
Translating by `-99` turns an exact `200.0` far edge into `101.0` and a `99.916…` near edge
into `0.916…`, and

```
float(0.916191339…) + float(101.0 − 0.916191339…) = 101.00000023841858
```

which `Math.ceil` sends to 102. Pointing east the near edge translates to exactly `0.0`, the
addition is exact, and the answer is 101. **731 of the 4620 cases have it**, and three of the
four arrows in evidence point west — so a model without the round trip would have looked
right on the reference cell and been wrong on the next arrow anybody drew.

This is `CONTEXT.md`'s twelfth caution with a geometry in it: a value that survives a narrower
type only by luck. Reproduced rather than corrected, because `img.ovl` records ij1's answer.

### Two ij1 quirks, reproduced

* **A double-headed arrow's box is short by one head.** `getBounds` calls `getShapeRoi()`
  once and `getShapeRoi` knows nothing about `doubleHeaded`; only `draw` and `drawPixels` do
  the `flipEnds()` dance. What `doubleHeaded` *does* reach is `calculatePoints`, which moves
  the tail inward by `shaftWidth*2`. `Image with Overlay`'s ROI 9 is one: reported
  `96,214,91,121` against endpoints `(93,340)-(186,215)`, so the drawn tail head at x=93 is
  3 px **outside its own bounds**.
* **A zero-length arrow reports `0,0,0,0`**, and the `super.getBounds()` fall-through at
  `:294` is unreachable. `calculatePoints` divides by its own length, so in Java every point
  is `NaN`; `createStrokedShape` of that is *empty*, and `ShapeRoi.setShape` reads the empty
  shape's `(0,0,0,0)`. Measured on all 420 zero-length cases — Python raises where Java
  yields NaN, so nothing about the fall-through could have been inferred.

`getFloatBounds()` is **not** overridden, so it still reports `Line`'s endpoint envelope. It
disagrees with `getBounds()` on all four arrows in evidence, and both columns are in the
reference for that reason.

## 4. Four wrong premises, three of them this repository's own

**1. The ticket's arithmetic was stale twice over.** It says *"11 to 12"* and *"25 to 24"*;
#52, #54, #55 and #57 moved twenty-three rows first, so the real move is **34 → 36 and
2 → 0**. Read off `len()`, not written down again — `executer.OPEN_SAMPLES_GAPS`' own comment
has now had that number wrong five times.

**2. `HeLa Cells (48-bit RGB)` was not waiting on #52.** The ticket names #52 as *"what its
remaining key waits on"*; #52 landed first, so by the time this opened, the row's whole cell
but one key was already reproducible and the gap was a single overlay ROI. Both rows' four
whole cells are asserted here.

**3. `awt-peer-metrics.tsv` was the wrong file.** The ticket points at it as *"the surface
that would answer both"*. It measures dialog **peers** at dialog sizes and has **no
`SansSerif` row at all** — it could not have answered either row. The thirty-second caution
on a pointer rather than on a count.

**4. `roi_decoder` said no specimen sets `SUB_PIXEL_RESOLUTION`, and four of the five text
ROIs set it.** The sentence was true of `single.tif` and false of a file already committed.
ij1 splits the bit two ways (`:192` for a rect, `:293-301` for a polygon); the rect arm is
built and the polygon arm still refuses, now for the narrower reason.

## 5. Evidence

* `tests/test_roi_bounds.py` — 30 tests. The two references asserted against **each other**
  first, then all 14 ROIs per index, then both rows' four whole cells, then the 4620-case
  arrow sweep, then the table's own properties.
* **Two doors on the target.** `command_effects.js` read these boxes off a Fiji that had
  *shown* the image; `roi_bounds_reference.js` reads them off a `RoiDecoder` with no window
  and no `ImageCanvas`. If they differed, `show()` would be moving a bound and the
  decode-time answer would be the wrong target. They agree on all 14.
* `tools/roi_bounds_survey.py --check` — the same comparisons as a command, with no JRE.

### The mutation sweep, and the two defects review found that it did not

**54 of 54 mutations caught, after three passes.** The first pass caught **32 of 48**, and
every one of the sixteen survivors was the sixteenth caution's shape — a term the five text
ROIs and four arrows satisfy for a second reason. Two of them were worth the trip:

* **The miter limit cannot be reached by any arrow.** Deleting it changes none of the 4620
  cases, because the sharpest join an arrow can make is `|μ| = 2.9241` against a limit of 10
  — `NOTCHED`'s half-angles are fixed at 20 and 120 degrees. That is *structural* inertness,
  not accidental, so it is recorded as the **gap** rather than as *"cannot fire"*
  (thirty-third caution), and the branch is driven on a synthetic chain: `|μ| = 1/cos(θ/2)`
  crosses 10 between **168 and 169 degrees**, where the emitted point count goes 9 → 8.
* **A box comparison could not see it and the point count could.** The first version of that
  test compared bounds either side of the boundary and both spellings gave the same box — the
  miter lands where the offset rectangles already reach. **The test passed under the
  mutation**, which is the same failure the sweep exists to find, met while writing the test
  for it. Two of the payload masks had it too: `0x400` alone leaves both spellings falling
  through to `LEFT`, and only `0x500` separates them.

### What code review caught that no mutation did

Two real defects, and both were in the arm the specimens do not take.

**1. `oldWidth` is the header box's width, not zero.** `Roi.java:155` sets `oldWidth=0` — and
`:158` overwrites it with `oldWidth=width` three lines later. A draft that read only the first
line put every `CENTER` box 300 px to the left of where Fiji draws it. Every text ROI in
evidence is `LEFT`, so nothing in the reference or the sweep could see it; **`update_bounds`
took only the origin**, so the correct term was not even reachable at the call site.

Settled by driving the real `TextRoi` at three header boxes — `roi-bounds-justification.tsv`,
now a pane of the probe, with `oldWidth` read off the object by reflection:

| header box | LEFT | CENTER | RIGHT | measured `oldWidth` |
| --- | --- | --- | --- | --- |
| `370,490,300,19` | 370 | **534** | 399 | 300 |
| `370,490,10,19` | 370 | **244** | 109 | 10 |
| `0,0,0,0` | 0 | **−134** | −270 | **1** |

Three boxes because one cannot separate `oldWidth` from a constant — with `oldWidth == 0`
every `CENTER` is 234. The last row also exercises `Roi.java:147`'s `width<1` clamp, and is
the one case where `int()`'s truncation toward zero differs from `math.floor`.

**2. `fonts` transcribed a method ij1 never calls.** `updateBounds` calls `TextRoi`'s own
`stringWidth` (`:544-547`), which returns `metrics.getStringBounds(s, g).getWidth()` — an
**unrounded `double`**, declared as one. The first draft transcribed
`FontDesignMetrics.stringWidth`'s `(int)(0.5 + width)` and cited it. The two agree on every
string in evidence because every advance is an integer, so no test and no mutation could
separate them; the citation named the wrong function, which is what review reads for.

Two smaller ones: ij1 runs the arrow's style and head-size guards as **independent
statements** (`:261-266`), so a style of 7 keeps style 0 *and still takes the file's head
size* — a draft fused them and dropped the head. And `fonts.py` said *"it has no imports,
deliberately"* in the same hunk that added `import pathlib`.

### The three that needed a boundary rather than a sample

Fixing the two defects moved three terms into arms no specimen reaches, and each needed a
*discriminating* input rather than a plausible one:

* the arrow's head-size guard tests **`style<=30`** where it means `headSize<=30`, so only a
  style byte **above 30** separates it from a guard on the style's validity — measured at the
  30/31 boundary, where the kept head goes 25 → 10;
* `oldWidth`'s ceiling needs a **fractional** header width, which no sub-pixel ROI in evidence
  has: all four are `41.0, 391.0, 191.0, 68.0` and the like;
* `oldX`'s truncation needs the justified origin to go **negative**, because with a positive
  one the fraction lands in the same integer either way — `int(141.75 − 90)` and
  `int(141 − 90)` are both 51.

And one branch turned out to have two provably equal arms. `getTextRoi`'s float constructor
(`:480-482`) is value-equal to the integer one *through* `updateBounds`, because
`Roi(double,…)` derives exactly `int(x)` and `ceil(width)` and `updateBounds` reads nothing
else — the float survives only into `bounds`, which nothing here keeps. A mutation collapsing
the branch survived because it **is** equivalent, so the branch is gone and the equivalence is
written down instead.

## 6. What this does not decide

* **The drawing.** Nothing here paints a `TextRoi` or an `Arrow`; `image_canvas.py` still has
  no overlay path, and [#63](https://github.com/aseeber/PyFiji/issues/63) is where a colour
  image gets one at all. `Arrow.draw`'s `AffineTransform`, its outline width and the
  `flipEnds` second head are named absences in `ij1/arrow.py`.
* **The three subtypes still refused** — `EllipseRoi`, `RotatedRectRoi`, `ImageRoi` — plus a
  `ShapeRoi` and a spline-fitted polygon. Each refuses by name and each is asserted to.
* **Italic text, and any size outside the table.** The probe extends both; guessing does not.
* **A zoomed remeasure.** `getScaledFont` derives the font at `size*mag`, a fractional pixel
  size the table has no row for, so `mag != 1.0` refuses by name. Every decoded overlay ROI
  is at 1.0, because `Roi.getMagnification` is `ic!=null ? … : 1.0` and a decoded ROI has no
  canvas.
* **`SansSerif` only.** `Monospaced` and `Serif` resolve to different faces (ADR 0003) and no
  ROI in evidence asks for either, so `fonts.advances` has no row for them.
