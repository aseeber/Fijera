# `ij.plugin.filter.Filler`, all five rows, across two submenus

[#426](https://github.com/aseeber/PyFiji/issues/426) — two hundred and thirty-three lines of
ij1 whose javadoc names four rows where the menus draw five, and **the first rows in this
port whose answer is an outline rather than a transform of every pixel.**

| row | tier | arg | measured arm | answer |
| --- | --- | --- | --- | --- |
| `Edit ▸ Clear` | specimen-dependent | `clear` | `ip.fill()` with the background colour, `Filler.java:89` | **runs** |
| `Edit ▸ Clear Outside` | specimen-dependent | `outside` | `ip.fillOutside(imp.getRoi())`, `:217` | **runs** |
| `Edit ▸ Fill` | specimen-dependent | `fill` | `ip.fill()` with the foreground colour, `:109` | **runs** |
| `Edit ▸ Draw` | specimen-dependent | `draw` | `roi.drawPixels(ip)`, `:118` | **runs** |
| `Analyze ▸ Label` | specimen-dependent | `label` | `IJ.error("Label", …)`, `:125-126` | **runs** |

The module is [`src/pyfiji/ij1/filler.py`](../../src/pyfiji/ij1/filler.py) and the tests are
[`tests/test_filler.py`](../../tests/test_filler.py). The reference is
`filler-reference.tsv` — **328 rows** measured under `jjs` with no Fiji running, by
`tools/filler_reference.js`, and diffed by `tools/filler_survey.py --compare`: 1,640 cells,
all agreeing, none refused.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket, which is where `docs/agents/measuring.md` §3 says a question about
`ij/process` and `ij/plugin/filter` belongs. `docs/wayfinder/fiji-locks.md` §3 records what
that classification cost here, which is two arms behind one gate.

## 1. Five rows in two submenus, and the class agrees with neither menu

`Edit ▸ Clear`, `Edit ▸ Clear Outside`, `Edit ▸ Fill`, `Edit ▸ Draw` and `Analyze ▸ Label` —
one class, five `Menus.addPluginItem` calls (`Menus.java:148-151` and `:214`), and **not one
of them in `IJ_Props.txt`**. That is #142's spanning clause earning a ticket for the second
consecutive landing, after `Filters`' six rows across three submenus.

It spans for a different reason than `Filters` does, and the javadoc says so: *"This plugin
implements ImageJ's Fill, Clear, Clear Outside and Draw commands"* — **four** rows, all in
`Edit`, all about the selection's interior. `label` is a fifth bolted on that shares the
file and nothing else: it is in `Analyze`, it is about the *measurement counter*, and its
first statement refuses. A ticket keyed on the submenu would have split a class whose four
real rows belong together; a ticket keyed on the class holds a fifth that does not.

## 2. `Analyze ▸ Label`'s whole answer is a refusal, and a click can never see anything else

`Filler.label:124-127`:

```java
if (!IJ.isMacro()) {
    IJ.error("Label", "To label a selection, enable \"Add to overlay\" in Analyze>\nSet Measurements and press 'm' (Analyze>Measure).");
    return;
}
```

`IJ.isMacro()` is `macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`).
`macroRunning` is set around `IJ.run` and cleared after it (`IJ.java:324-327`); a menu click
goes through `Executer.run` directly and sets nothing. **PyFiji's fork is in the same place**
— `executer.run` is `IJ.run` and owns the bracket, and the click path does not
(`ij.Ij.set_macro_running`) — so the two agree without anything being arranged.

All eight `label` rows of the reference therefore leave the pixels alone and carry that
sentence, over every selection type including none. The row is in `filler.BUILT_LABELS`
anyway, and that is the point: `executer.is_built` asks *"does a click on this label run
something"*, and here what it runs is ij1's own error.

**The newline is inside the string.** ij1 splits `Analyze>` from `Set Measurements` with a
`\n` at `Filler.java:125`, so the dialog is two lines. `filler.LABEL_REFUSAL` carries it and
`LABEL_REFUSAL_CELL` is the flattened form the TSV holds — derived from the first rather
than typed, because two spellings of one sentence is how they drift.

## 3. `ip.fill()` takes no mask, and `SUPPORTS_MASKING` is the whole reason

This was the transcription's own bug and it cost twelve cells.

`ImageProcessor.fill()` is `process(FILL, 0.0)` (`:1718-1720`), and `process` walks
`roiX..roiX+roiWidth` with no mask anywhere in it. ij1's javadoc says so in as many words:
*"Fills the image or ROI bounding rectangle with the current fill/draw value. Use fill(Roi)
or fill(ip.getMask()) to fill non-rectangular selections."* So **`Edit ▸ Clear` over an oval
fills the oval's bounding box**, and what puts the corners back is `PlugInFilterRunner`
restoring the outside of the mask after `run` returns (`PlugInFilterRunner.java:271`).

That is why `Filler.setup` adds `SUPPORTS_MASKING` to exactly the three arms that call
`fill()` — `clear` with an area selection, `fill`, and the terminal `else` — and to none of
the three that draw. A flag word that looked like decoration is the only thing standing
between an oval `Clear` and a square hole.

The first version of `filler.Filler._fill_selection` passed `roi_mask(...)` through, which
is the reading a careful author takes from *"`ip.setRoi(roi)` sets the mask"*. It disagreed
with ij1 on twelve cells over ten rows, **every one of them a non-rectangular selection** —
and on the rectangle rows, which is what a thinner reference would have measured, it agreed
perfectly. `tests/test_filler.py`'s first experiment puts the bug back and counts.

## 4. Two lines apart, `clear` and `fill` call two different `drawPixels`

`Filler.clear:85` is `roi.drawPixels()`. `Filler.fill:107` is `roi.drawPixels(ip)`.

The no-argument form is deprecated (`Roi.java:1478-1485`) and draws on `imp.getProcessor()`
— **not** on the `ip` the runner handed the method. The runner then writes its own copy
back over the top, so the row leaves the image exactly as it found it.

Measured, not read:

| row | `out_md5` vs `in_md5` |
| --- | --- |
| `clear` / `line` | **unchanged** |
| `clear` / `polyline` | **unchanged** |
| `clear` / `wideline` | moved — that arm is `ip.fillPolygon(roi.getPolygon())`, which takes `ip` |
| `fill` / `line` | moved |
| `fill` / `polyline` | moved |

So `Edit ▸ Clear` with a thin line selection is a menu row that runs, reports success and
does nothing, and `Edit ▸ Fill` with the same selection draws. Nothing in the menu says so
and nothing in the class comments on it.

## 5. `Clear Outside` turns on a rasteriser, and reading the source is what said which one

`ImageProcessor.fillOutside` (`:1756-1770`) throws the selection's own mask away:

```java
ShapeRoi s1 = roi instanceof ShapeRoi ? (ShapeRoi)roi : new ShapeRoi(roi);
ShapeRoi s2 = new ShapeRoi(new Roi(0,0, width, height));
setRoi(s2.xor(s1));
fill(getMask());
```

Two `ShapeRoi` constructions and an XOR. The obvious fear is `java.awt.geom.Area` and a
`Graphics2D` — the rasterisation [#335](https://github.com/aseeber/PyFiji/issues/335) named
and `ij1/lut_viewer.py` refuses on — which would have made this row unbuildable and sent it
to the mechanism queue.

**It is not.** `ShapeRoi.getMask` (`ShapeRoi.java:1034-1060`) still carries that version,
commented out, above a note dated January 2018: *"would in principle work, but is very
inaccurate … For near-vertical polygon edges of 1000 pixels length, the deviation can be
>0.8 pixels in x."* What runs is `new PolygonFiller(fpoly.xpoints, fpoly.ypoints, …)` — the
class `ij1/polygon_filler.py` already is.

This is `docs/agents/measuring.md` §2's rule paying: *"measure values, read rules"*. A
measurement of one oval would have said the two masks agree and left the mechanism question
open; the source says which mechanism, and the twelve-box sweep then says how far the
agreement goes.

## 6. Eleven boxes of twelve agree, and the twelfth is the one worth having

The `mask` group asks `OvalRoi.getMask()` and `ShapeRoi(oval).getMask()` for the same box,
twelve times. Eleven give byte-identical arrays. `2x9` does not:

```
OvalRoi.getMask()  2x9        ShapeRoi(oval).getMask()  2x8
  ..                            ..
  ##                            ##
  ##                            ##
  ##                            ##
  ##                            ##
  ##                            ##
  ##                            ##
  ##                            ##
  ..
```

The oval's mask has an empty first **and** last row; the polygon traced off it —
`(2,8)(0,8)(0,1)(2,1)` — spans only the seven between, so `ShapeRoi` builds its array at a
height of 8 where `OvalRoi` built one at 9. **Fourteen pixels are marked either way.**

That is a difference in an intermediate, so the group does not grade the arrays: it grades
each mask **placed into a common 32×32 canvas at its own bounds**, and both bounds go into
the ungraded `state` column so the difference is recorded rather than argued away. And the
argument is settled where it can be — `ovalthin` is `OvalRoi(3, 2, 2, 9)`, a selection in
its own right, and the `door`/`fillOutside` rows drive it over all five specimens. Those
five cells agree, which is what lets `image_processor.fill_outside` be a set difference over
the selection's own mask.

A sweep of one box, or of twelve boxes all with odd axes, would have found nothing.

## 7. `drawDot` is two rasterisers for one shape and nothing makes them agree

`ImageProcessor.drawDot:1374` forks on whether the dot's box is wholly inside the clip
rectangle. The edge arm evaluates `xx*xx+yy*yy<=r2` itself; the interior arm asks
`new OvalRoi(0,0,lineWidth,lineWidth).getMask()`. **Those are two different answers to
"which pixels are in a circle of this diameter", and ij1 picks between them by position.**

So the same dot is one set of pixels in the middle of an image and possibly another at the
border, and a caller reaching `drawDot` only through `lineTo` — which is every caller in
`Filler` — never names either arm. The reference sweeps four widths at one centre over five
specimens, and `tiny8` is 5×3, so both arms are graded.

The interior arm also ends by resetting the processor's roi to the whole image and its mask
to null (`:1388-1390`). That is bookkeeping ij1 needs because `fill` reads both off the
processor; a port passing the value as an argument has neither to reset, which is the third
such pair this class produced — the others being `clearOutside`'s `getForegroundValue`
round trip and `drawPixels`' line-width save and restore.

## 8. A rectangle's outline is a pixel bigger than its bounds, twice

`Roi.drawPixels:1497-1500` is `drawRect(x, y, width+1, height+1)` at line width 1 and
`drawRect(x, y, width, height)` above it. `ImageProcessor.drawRect:1307-1313` then draws a
one-wide outline whose last column is `x+width-1` — *inside* the box it was given.

The `+1` and the `-1` cancel, so the outline lands on the box's own four sides. Delete
either and it moves by a pixel on two of them, which is the third experiment in
`tests/test_filler.py`: dropping the `+1` moves nine cells over six rows.

And `PolygonRoi.drawPixels:332` loops from `i=1` where `ImageProcessor.drawPolygon:1348`
loops from `i=0`. One degenerate `lineTo` of difference, and it is the difference between a
one-vertex selection painting a pixel and painting nothing — which is why
`image_processor` has both `draw_polygon` and `draw_polyline` and they are not one function
with a flag.

## 9. What the class asks of the selection, and what it never asks

`setup` returns **two different flag words for one label**: `Edit ▸ Clear` is 1119 with an
area selection and 1055 with a line or text one (`:36-39`). No other row in this port does
that, and `tests/test_plugin_filter_runner.py` records it as the fifth refusal shape its
`is_filter` union is blind to.

A point selection is refused by `clear` and by `fill`, each with the same two words under a
different dialog title (`:33`, `:50`), and by none of the other three. `outside` is the one
worth following: a point is not a line, so it gets past `isLineSelection()` and is stopped
by `fillOutside`'s own `!roi.isArea()` instead — **with no message at all**. Three
different silences over one selection, and the reference has a cell for each.

And nothing in the class tests the roi for null. `ROI_REQUIRED` is the **runner's** guard,
so `Filler.draw:118` dereferences a null selection the moment anything drives `run`
directly. The reference has one `THREW` row and that is it, declared in both directions by
`EXPECTED_THROWS` — an undeclared throw fails `--measure`, and so does a declaration that
stops firing.

## 10. What the port reaches, and the five things it names instead

Nine new refusals landed with this ticket and **seven of them name one mechanism**:
`ImageProcessor.drawString`, which rasterises through a `BufferedImage` under a `Graphics2D`
with `Java2.setAntialiasedText` (`:1439-1467`). `hyper_stack_maker.label_hyperstack` already
refuses on it and `lut_viewer` names the same `Graphics2D`. A tree with one rasteriser would
retire seven refusals at once, which is why `tools/port_barrier.py`'s note calls this **one
absence counted nine times** rather than nine narrowings.

The five that are this class's own:

* `Filler.setup` on a text selection — `TextRoi.getAngle()`, a field `ij1/text_roi.py` does
  not carry, because PyFiji has no `TextRoi` class at all.
* `Filler._clear`'s `TextRoi.clear(ip)` arm.
* `Filler._fill`'s `fillValueSet` arm — and **both disjuncts of `:98` are the same absence**:
  `IJ.isMacro()` is false without a macro interpreter, and `fillColorSet` is written only by
  `ij/macro/Functions.java:772`, `:790` and `:816`. One missing mechanism, two ways to reach
  the same arm.
* `Filler._label`'s two macro arms and `_draw_particle_labels`, which also wants
  `ResultsTable.X_CENTROID` — a fixed column index `ij1/results_table.py` does not carry.
* `Filler._draw_label` itself.

Outside the class: `roi.line_area_mask` refuses `convertLineToArea`'s polyline arm
(`Roi.java:2763-2820`), which `Filler.fill:101`'s `isStraightLine()` guard means no click can
reach; and `roi.draw_pixels` and `image_processor.roi_mask` both refuse a rounded rectangle's
corners, which are a `Graphics2D` stroke.

## 11. The float arm of `PolygonFiller` had predicted its own caller

`polygon_filler.py`'s docstring has said since #107 that seven of its mechanisms are inert
for its only caller — a wand outline is rectilinear, every edge is horizontal or vertical,
and the set of distinct `eslope` values over all 36 traced polygons is exactly `{0.0}`. It
named what would change that: *"a second caller with a diagonal edge reaches all seven."*

`Edit ▸ Fill` on a wide straight line is that caller. `Roi.convertLineToArea`
(`Roi.java:2751`) builds a `RotatedRectRoi` out of four **float** vertices at whatever angle
the line was dragged at, and `PolygonRoi.getMask:1245` hands them to the filler with the
fractional part of the box as an offset. So `eslope` is no longer `{0.0}`,
`updateXCoordinates` moves `ex` every row, and `sortActiveEdges` is re-entered.

The float arm of `buildEdgeTable` was a named absence and is now built. It differs from the
integer arm in three things and none of them is the coordinate type: it drops a side that
never reaches row 0, it rounds each end to a pixel row *before* testing for a horizontal, and
it measures the half-pixel shift from the rounded row rather than from the vertex.

The **spline** third of `PolygonRoi.getMask`'s choice is still absent, because nothing here
fits a spline.

## 12. Two defects in the instruments, and both were in the reading rather than the writing

Neither is in ij1 and neither is in the port.

**`imp.setRoi(null)` is a `NoSuchMethodException` under Nashorn.** `ImagePlus` declares
`setRoi(Roi)` and `setRoi(Rectangle)`, and a JavaScript `null` matches both — so the first
run of the oracle recorded 24 rows of *"Can't unambiguously select between fixed arity
signatures"*, every one of them in the group whose subject is *"no selection at all"*, which
is the arm three of these five rows fork on first. `imp.deleteRoi()` is what ij1 itself calls
and cannot be ambiguous.

**`csv.DictReader`'s default `quotechar` is `"`, and no oracle here quotes anything.**
`cell()` strips tabs and newlines and nothing else, so a cell that *starts* with a double
quote is silently unquoted on the way back in — and one does: `Filler.clearOutside:212` is
`IJ.error("\"Clear Outside\" does not work with line selections.")`. Eight rows reported as
divergences in which PyFiji had the string exactly right and the reader had eaten ij1's first
and last characters. `filler_survey.read_reference` passes `quoting=csv.QUOTE_NONE`; the five
`read_env` functions above it in `tools/join_keys.py`'s population do not, and none of their
tables happens to hold a cell of that shape.

An instrument that edits its own input is the shape `docs/agents/testing-instruments.md`
warns about, and a reader is part of the instrument.

## 13. Resolving one class writes two preferences, and #89's size test would have called it a load

`ij.gui.PointRoi`'s static initialiser is:

```java
static {
    setDefaultType((int)Prefs.get(TYPE_KEY, HYBRID));
    setDefaultSize((int)Prefs.get(SIZE_KEY, 1));
}
```

and each of those two setters ends in `Prefs.set(KEY, value)` (`:540`, `:568`). So **naming
the class reads two defaults out of an empty table and writes them straight back into it**,
and `Prefs.ijPrefs` holds `.point.size` and `.point.type` before the oracle's first row.

#89's witness for *"this run did not read the team's `IJ_Prefs.txt`"* is that `ijPrefs` is
empty, and by that test this run failed. It did not read the file — `Prefs.load` brings in
roughly 196 entries, not two, and every key is one this script can name. So the witness had
to become the **key set**: `prefs.foreign` is what is left after this run's own two are
accounted for, and `--measure` refuses the table unless it is empty.

A point selection is in the roi vocabulary because `Filler.setup` forks on `Roi.POINT` twice,
so there is no version of this oracle that avoids the class. The hazard is now in
`docs/agents/measuring.md` §3 beside `Opener`'s.
