# `Image ▸ Overlay ▸ Flatten`, and which shapes Java2D lets a port reproduce

[#526](https://github.com/aseeber/PyFiji/issues/526). `ImagePlus.flatten`
(`ImagePlus.java:3211-3243`) gated four labels, and the whole of its difficulty was one
statement:

```java
g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,
    antialiasRendering?VALUE_ANTIALIAS_ON:VALUE_ANTIALIAS_OFF);
```

with `antialiasRendering` defaulting to `true` (`:99`). So a faithful flatten has to match
**Java2D's rasteriser**, not ij1's arithmetic — and that is not a thing to settle by reading.
`tools/flatten_reference.js` drives `flatten()` over twenty selections in a JVM with no Fiji
in it and commits **every flattened raster whole**, one `row.NN` cell of `RRGGBB` per image
row, in `docs/wayfinder/flatten-reference.tsv`. A digest would say *differs*; this question
needed *where*.

The answer is a clean partition, and it is a fact about Java2D rather than about ij1.

---

## 1. The answer, in one table

Every row read off the `java2d` group, which draws one primitive into a `TYPE_INT_ARGB`
buffer twice — once with `KEY_ANTIALIASING` ON and once OFF — and counts distinct colours.
`KEY_STROKE_CONTROL` is left at its default, which is `STROKE_NORMALIZE`, because that is
what `flatten` leaves it at.

| primitive | colours, AA off | colours, AA on | identical rasters? |
|---|---|---|---|
| `drawRect(4,4,8,8)` | 2 | **2** | **yes** |
| `fillRect(4,4,8,8)` | 2 | **2** | **yes** |
| `drawLine(2,8,13,8)` — axis-aligned | 2 | **2** | **yes** |
| `BasicStroke(3)` + `drawRect` | 2 | **2** | **yes** |
| `BasicStroke(2)` + `drawRect` | 2 | 8 | no |
| `drawLine(2,2,13,13)` — exactly 45° | 2 | 7 | no |
| `drawLine(2,3,13,11)` — any other slope | 2 | 18 | no |
| `drawOval(4,4,8,8)` | 2 | 14 | no |
| `drawPolygon` | 2 | 44 | no |
| `drawRoundRect(4,4,8,8,4,4)` | 2 | 9 | no |
| `drawString("Ab")` at SansSerif 9 | 2 | 32 | no |

**Two colours means the pen at full coverage**, which integer drawing reproduces exactly —
and for those four the antialiased raster is *byte-identical* to the un-antialiased one.
`STROKE_NORMALIZE` is why: it snaps a thin axis-aligned stroke back onto pixel centres, so
the hint has nothing to blend. More than two means Java2D laid down partial coverage, and
reproducing that would mean reproducing its rasteriser.

**The odd/even split on stroke width is the same mechanism from the other side.** An odd
width centres on a pixel; an even one centres on a pixel *boundary* and straddles it. That
is why `BasicStroke(3)` is reproducible and `BasicStroke(2)` is not, and it is the clearest
single specimen in the table of what `STROKE_NORMALIZE` does.

`tests/test_flatten.py::test_antialiasing_changes_nothing_for_the_four_primitives_this_port_draws`
asserts the partition by **deriving** it — the set of primitives whose two rasters agree is
computed and compared against the four, so a JDK whose rasteriser moved would fail rather
than quietly re-partition the port's refusals.

---

## 2. The finding that made the method buildable: a canvas with no pixels

Before any pixel, a question that looks fatal. `ImageCanvas.paint:217` diverts to
`paintDoubleBuffered` whenever a selection **or** an overlay is present — which is every
flatten worth doing — and `:539` is:

```java
offScreenImage = createImage(srcRectWidthMag, srcRectHeightMag);
```

on a `java.awt.Canvas` that `flatten` constructs at `:3219` and **never adds to a
container**. `Component.createImage` returns **null** for a peerless heavyweight, and
`paintDoubleBuffered` catches `OutOfMemoryError` and nothing else. The reference asks ij1
directly rather than reasoning about it (`canvas` group):

```
canvas  gray16  rect  OK  canvas.peer      false
canvas  gray16  rect  OK  createImage      null
canvas  gray16  rect  OK  paint.outcome    java.lang.NullPointerException
canvas  gray16  rect  OK  paint.ink        0
```

So that path really is a `NullPointerException`. **What keeps `flatten` off it is a zero
nobody would look for**: `:222`'s `if (imageWidth!=0)`. The canvas is built on
`createImagePlus()`'s output (`:3216`), which is `new ImagePlus()` with the type, the
calibration and the properties copied and **no processor at all** (`:2649-2665`) — so
`imp2.getWidth()` is 0 and `ImageCanvas`' constructor caches 0.

The flattening canvas therefore carries the overlay and the selection and no pixels, and the
pixels arrive from `flatten`'s own `g.drawImage(getImage(), 0, 0, null)` one statement
earlier. Three more statements fall out of the same zero and are not transcribed because
they cannot fire: `:231-232`'s `updateImage` (guarded on `imageUpdated`, false on a fresh
canvas), `:234-236`'s `drawImage` (guarded on `imp.getImage()`, null with no processor), and
`:242`'s zoom indicator (`srcRect.width<imageWidth` is `0<0`).

PyFiji reproduces the zero rather than the workaround: `ImagePlus.create_image_plus` builds a
`(1, 1, 1, 0, 0)` array, and `image_canvas.paint` is the `imageWidth==0` arm alone.

---

## 3. What runs, and what refuses by shape

`Flatten` **runs**. Its committed cell (`docs/wayfinder/command-effects.tsv:244`) is a
17-slice 8-bit stack with `ovl=1:4,4,8,8` and `roi=32,32,16,16` driven under macro options,
and the recorded output is a third window with `img.bd=8>24`, `img.n=17>1`,
`img.ovl=1;0:4,4,8,8>none`, `img.roi=0:32,32,16,16>none` and `img.title=s.tif>s-1.tif`. Each
of the five is `flatten`'s or `OverlayCommands.flatten`'s own doing:

* `crop("whole-slice")` at `:3215` for the plane count;
* the `TYPE_INT_ARGB` buffer for the depth;
* the carrier being thrown away for the overlay and the selection;
* `WindowManager.getUniqueName` at `OverlayCommands.java:340` for the title, which **always
  suffixes** — the loop starts at 1 and never tests the bare name, which is why the output
  is `s-1.tif` and not `Flat_s.tif`.

`:3223-3226` is why no measured cell has ever carried both an overlay and a selection: an
overlay **deletes** the selection unless the selection is a point. So the two can never both
be drawn, and the `gray-sel` half of the reference is the only half that measures the eight
handles `Roi.draw:1354-1362` adds when `overlay` is false.

**The refusals are per shape and they are inside the built row.** A rectangle draws — with
or without a stroke colour, a fill colour, an odd stroke width, or an edge the image clips —
and so does an axis-aligned `Line` hung on an overlay. Everything else raises
`NotTranscribed` from `pyfiji/raster_painter.py` at the point Java2D would have drawn,
naming the measurement rather than the shape's difficulty. That costs nothing, because the
buffer is a local of `flatten`: an exception discards it whole, so there is no half-inked
image for anybody to see.

Three of the twenty shapes never reach a painter at all — `rotrect`, `composite` and `text`
are ij1 **subclasses** ADR 0007 §6 declines to have, so PyFiji cannot construct them. One of
those three is worth naming rather than dropping: `composite`'s ij1 ink is **one colour**,
because a `ShapeRoi` over two axis-aligned rectangles has only axis-aligned edges. It is
declined by the data model and not by the rasteriser, and the reference records the pixels
that say so.

### The grade

`tools/flatten_survey.py --compare` drives PyFiji over every cell the reference recorded:

```
1772 reference cells over 80 drives: 798 compared, 798 agree, 0 disagree, 974 gated
```

Each compared cell is a whole image row of `RRGGBB`, over four specimens (8-bit, RGB, a
3-slice stack, and the selection path with its handles). The gates are printed one shape at
a time with the sentence PyFiji refused by, because a shape that disappears from the
arithmetic is a shape nobody re-examines.

---

## 4. Where the other three labels went

The ticket's body says `ImagePlus.flatten` gates four labels, and it does. **One ran.**
That is `report_mechanism_queue`'s standing warning arriving as a clean specimen: paying a
mechanism buys the rows that were waiting on **only** it.

| label | before | after |
|---|---|---|
| `Flatten` | `ImagePlus.flatten` | **runs** |
| `Calibration Bar...` | `ImagePlus.flatten` | `Java2D's antialiased coverage` |
| `PNG...` | `ImagePlus.flatten` | `an ImageIO encoder` |
| `Jpeg...` | `ImagePlus.flatten` | `an ImageIO encoder` |

**`Calibration Bar...` stops *inside* the method it was waiting on.** `run:132` is a call
this port now makes; what it is handed is the overlay `updateColorBar` assembled one
statement earlier, and `:371` hangs a `TextRoi` per label on it. The bar's other two element
kinds are reproducible — rectangles at `:247` and `:318`, a **horizontal** `Line` at `:310`
— so the labels alone are what stop the row, and the measurement above prices them at 32
distinct colours against 2.

**`PNG...` and `Jpeg...` stop one statement past it, in the same place.**
`PNG_Writer.java:60` is `ImageIO.write(imp.flatten().getBufferedImage(), "png", file)` and
`JpegWriter.java:62-76` is `getImageWritersByFormatName("jpeg")` plus an `ImageWriteParam`.
[#517](https://github.com/aseeber/PyFiji/issues/517) retired `ij.plugin.PNG_Writer` and
`ij.plugin.JpegWriter` into `ImagePlus.flatten` on the finding that both writers flatten
before they encode — which was right, and one statement early. They come back as **one**
name, because the two statements are one JDK subsystem.

So the vocabulary goes one out and two in: `MECHANISM_NAMES` 34 → 35, and the queue 77 → 76.

> **LATER ([#572](https://github.com/aseeber/PyFiji/issues/572)): `PNG...` runs, `Jpeg...`
> does not, and the collision outlived the landing.** The row above the pair is still right
> about where they stop and about it being one subsystem. What it could not say is that one
> subsystem is not one difficulty: PNG's encoder has four free choices and all four fell to a
> single `jjs` round over 115 designed cases, where JPEG's is a DCT and a quantisation table
> and `:62-76`'s `ImageWriteParam` carries a **lossy** quality PNG has no counterpart for. So
> the third row of the table above now reads **runs**, the fourth is unchanged, and
> `an ImageIO encoder` keeps one label. `save-as-writers.md` §7 is the account.

### Why `Java2D's antialiased coverage` is not a second spelling of `java.awt.Graphics2D's own rasterisation`

The tree already held a mechanism named for Java2D ([#335](https://github.com/aseeber/PyFiji/issues/335)),
and the two are distinguished by their site sets rather than by their wording.

* The older one seeds on `ImageProcessor.drawString` and `LookUpTable.drawColorBar` —
  drawing **into a processor** — and its comment says the difficulty is that *PyFiji has the
  API and not the pixels*.
* #526 made that premise too wide. `RasterPainter` reproduces four Java2D primitives byte
  for byte, measured over twenty selections. What is absent is no longer *the rasteriser*
  but the antialiased **coverage** of the shapes `STROKE_NORMALIZE` does not snap.

A row filed under the older name would now read as waiting on a thing this port has.
`tests/test_flatten.py::test_the_new_name_is_not_a_second_spelling_of_the_older_rasterisation_entry`
asserts the two site sets are disjoint, which is the half a rename could not fake.

> **BOTH NAMES ARE RETIRED NOW, AND THE SECOND ONE WENT WITH THE THING IT NAMED PAID.**
> #622 took `java.awt.Graphics2D's own rasterisation` by re-reading it; and
> [#629](https://github.com/aseeber/PyFiji/issues/629) measured the coverage — the
> greyscale `VALUE_TEXT_ANTIALIAS_ON` table, `src/pyfiji/ij1/glyph_pixels_grey.txt`, 0
> differing pixels of 1,658,880 between the two hint settings its labels reach it by — so
> `Show LUT` runs and `Java2D's antialiased coverage` is gone too.
>
> `Calibration Bar...` did **not** run, and that is the finding. With the rasteriser built,
> `ImagePlus.flatten` over that row's own 136-element overlay returned a digest instead of
> raising: five `TextRoi`s went down `roi.draw_roi`'s RECTANGLE arm and drew their **boxes**,
> because ADR 0007 §6 makes a `Roi` one class with a subtype and `ImageCanvas.java:418-419`'s
> fork had nowhere to land. The sentence `image_canvas._draw_roi` had carried since #526 —
> *"`:418-419`'s `TextRoi` fork is refused one level down"* — was a prediction read as a
> statement for 103 tickets, and one level down had no test for the subtype at all. The row
> re-files onto `ij.gui.TextRoi.drawText`, which keeps two thirds of this name's site set,
> and the silent arm is now a raise.
>
> **So the table above is right about where this row stops and wrong about why.** #526 priced
> the labels at *32 distinct colours against 2*, and that price was real and is paid; what is
> left is four fifths of a method — the font, the justification, the background fill and the
> `getAngle` rotation — that was never about antialiasing at all.

---

## 5. Two things the walk could not see, written down rather than worked around

**`mechanism_reach`'s extractor cannot follow a cast receiver.** The statement
`Calibration Bar...` stops at is `((TextRoi)roi).drawText(g)` (`ImageCanvas.java:419`), and
`_targets` resolves no class from it — the same blind spot as #321's bare `super(` and
#331's package-qualified name. `check`'s `second-reading:` clause found it in its usual
shape: the port said the row was waiting and the walk said it could not get there. So
`SITES` holds **two** members for that name, `ImageCanvas.drawRoi` as the nearest node the
graph can see and `TextRoi.drawText` as the statement the row really stops at, with the
reason beside them.

**A citation moved *inwards*.** `tests/test_command_registry.py`'s set of ij1 files cited by
live refusals is one out and one in: `ImagePlus.java` leaves, because the only sentence
holding it was `Flatten`'s and that row ran; `ImageCanvas.java` arrives, because
`Calibration Bar...` re-filed onto a statement inside the method that was built. Building a
method can therefore *add* a file to that set — a direction it had not been moved in.

---

## 6. What is still absent, named rather than built

* **An axis-aligned `Line` as a *selection*.** Its ink is reproducible — the reference
  measures it — but `Line.draw:407-413` draws three handles through `Roi.drawHandle`'s
  `LINE` branch (`Roi.java:1441-1444`), which keys off `length*mag` against thresholds of
  150 and 50 where the area branch uses `width*height*mag*mag` against 7500 and 1500.
  `roi.handle_size_for` has named that gap since #38 and no PyFiji selection has ever
  reached it, because `ui/canvas.py` builds rectangles.
* **`Roi.setFlattenScale`** (`Roi.java:2878-2880`), whose only writer is
  `ImagePlus.setPointScale:3193-3199`. Unreachable until a point selection can be drawn at
  all, which the painter refuses.
* **`ImagePlus.flattenStack`** (`:3252-3283`), named from inside the built row: it walks the
  stack and writes back into the image it was given, where `flatten()` returns a new one.
  Unreachable from either PyFiji door — a click on a stack stops in `IJ.setup_dialog` one
  statement earlier, and a macro drive takes the `macroOptions` arm that never sets
  `DOES_STACKS`.
* **Overlay labels.** `ImageCanvas.drawOverlay:319` reads `Overlay.getDrawLabels()`, one of
  the properties ADR 0007 §6 declines, and `false` is what an overlay made by
  `Add Selection...` carries — which is why no drive in the reference records label ink.

## 7. Two absences that evaporated sideways

Both are worth recording because neither was this ticket's subject, and both were found by
an instrument rather than by reading.

* **`ImageCanvas.setShowAllList(null)` in `OverlayCommands.remove`** (`:295-297`) was named
  as not transcribed on the grounds that *"`ij1/image_canvas.ImageCanvas` has no such
  field"*. `ImagePlus.flatten:3230` needed one, so the field arrived four hundred lines away
  in the same commit and the absence stopped existing. `tools/silent_arms.py` printed it:
  building `flatten` made `overlay_commands` a live caller of `get_canvas`, which put the
  item in front of the `subject` gate.
* **`Clipboard.getTransferData`'s visible-overlay arm** (`Clipboard.java:169-171`) was a
  refusal and is now `imp = imp.flatten()`. Its shape bargain is the same as the menu row's:
  a rectangle publishes, an oval raises inside the one statement.

## 8. §4's table closes, and the last label had **two** things in the way

[#636](https://github.com/aseeber/PyFiji/issues/636) ran `Calibration Bar...`, so all four
labels §4 tabulates now run. The column that table calls *after* has needed three more
entries since it was written, and the whole history is worth one line each because the last
of them is the finding:

| label | #526 left it at | then | then | now |
|---|---|---|---|---|
| `Flatten` | **runs** | | | **runs** |
| `Calibration Bar...` | `Java2D's antialiased coverage` | `ij.gui.TextRoi.drawText` (#629) | | **runs** (#636) |
| `PNG...` | `an ImageIO encoder` | **runs** (#572) | | **runs** |
| `Jpeg...` | `an ImageIO encoder` | **runs** (#628) | | **runs** |

**The overlay walk now has a third arm.** `ImageCanvas.drawRoi:418-419` forks a `TextRoi`
out to `TextRoi.drawText`, and ADR 0007 §6 — one `Roi` class carrying a subtype where ij1
has a hierarchy — leaves no override to put it in. The fork is a `roi.subtype` test in
`roi.draw_roi`, one line above the `roi.type` test that was already there, and the body is
`text_roi.draw_text`. The ADR is followed and not amended: nothing gained a back-pointer,
nothing gained a subclass, and the four screen numbers arrive from the canvas exactly as the
rectangle arm's do. §3's partition gains the row *"a text element"*, and the reason it is
reproducible is different in kind from the other two: `drawRect` and an axis-aligned
`drawLine` reproduce because Java2D's `STROKE_NORMALIZE` snaps them, and a glyph reproduces
because [#629](https://github.com/aseeber/PyFiji/issues/629) **measured** its coverage into
`src/pyfiji/ij1/glyph_pixels_grey.txt`. A table, not a rule.

**And §4's sentence about where that row stopped was right and incomplete for 103 tickets.**
It says *"the labels alone are what stop the row"*, which was true, and the labels turned out
to be stopped by two separate things:

1. **`TextRoi.drawText` itself**, which this landing transcribed. Five statements §4 never
   priced — the font, the justification, the background fill, the `getAngle` rotation and the
   per-line `drawString` — of which only the last was ever about antialiasing.
2. **`calibration_bar.add_text` placing every label 13 px low.** `CalibrationBar.java:371`
   calls `new TextRoi(todisplay, x+5, yLabel+fontHeight/2, font)`, which is the
   `(String,double,double,Font)` overload at `TextRoi.java:48-58` — the **one constructor of
   six** that subtracts `metrics.getAscent()` from the `y` `updateBounds` returned. The
   argument is a baseline. `ScaleBar.java:329` calls the `(int,int,String,Font)` overload at
   `:71-74`, where it is a top edge, and the transcription had read this one that way too.

The second is the part worth keeping. **No reference in this tree could have found it**:
`command_survey.overlay_string` reads `getBounds`, and the right and wrong readings give the
same box *width* and *height* and differ only in `y`. Nothing in the committed cells, the
`roi-bounds` tables or `flatten-reference.tsv` reads that coordinate for a bar label. The only
instrument that could answer was the pixels, and there were no pixels to compare until there
was a rasteriser to draw them with — so a defect introduced at #354 survived four mechanism
re-filings, each of which was looking straight at it.

**And the same re-reading found a refusal that was wrong about its own premise.**
`Filler.setup:24-28` forks a `draw`/`fill` on a **rotated** text selection into an `IJ.error`
and a `DONE`; PyFiji refused the whole fork, on the stated ground that `getAngle()` was a field
`ij1/text_roi.py` does not carry. `Roi.angle` has been a field since
[#378](https://github.com/aseeber/PyFiji/issues/378). What made the question *behave* as
unanswerable is one layer down — `roi_decoder._text_roi` read the blob's angle
(`RoiDecoder.java:477`) and dropped it, so every decoded text selection reported `0.0` whatever
the file said. **The premise was false about the tree and true about the tree's behaviour, and
nothing here distinguishes those two**: `claim_audit` is green on it, because
`command_survey.py:1187-1192` rules `ij.gui.TextRoi` out as a mechanism name. The arm has no
drawing in it and is transcribed; an unrotated selection now falls through to
`roi.draw_pixels`, where ij1 puts it. ij1's own message points the user at
`Image > Overlay > Add Selection` — the route that *would* draw rotated text, through the
overlay and the method this landing built.

**The answer was already in the tree.** `about_box.text_roi_bounds` transcribes the same
constructor for `AboutBox.java:70`, ascent and all, and has since #601. Two modules spelled
one statement and one of them was wrong; they call `text_roi.box_from_baseline` now, which is
the smallest change that makes *"they agree"* unnecessary to assert. That is #629's own
lesson — `tools/java_text_ref.js:44` held the right number in a comment while a wrong sentence
stood for a whole ticket — arriving a second time, in a second shape, on the next row along.
