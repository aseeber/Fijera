# `ij.plugin.filter.XYWriter` — one row, one chooser, and one fork two classes lie about

[#450](https://github.com/aseeber/PyFiji/issues/450). `File ▸ Save As ▸ XY Coordinates...`
(`IJ_Props.txt`'s `save15`), measured by ij1 under `jjs -cp ij-1.54p.jar` with no Fiji
running, no window shown and no preference file read.

    .venv/Scripts/python.exe tools/xy_writer_survey.py --write-synth
    .venv/Scripts/python.exe tools/xy_writer_survey.py --measure
    .venv/Scripts/python.exe tools/xy_writer_survey.py --compare

**24 cases, 230 graded cells over 23 of them, 10 gated over one, and every ungated cell
agrees** — plus **22 outlines** of the two polygon accessors, eleven selections apiece, of
which 20 are graded and 2 gated, and 18 samples of `IJ.d2s(n,4)` of which 17 agree. The
reference is
`docs/wayfinder/xy-writer-reference.tsv`; the witness cells `--measure` refuses on and the
three env groups are `docs/wayfinder/xy-writer-env.tsv`. The port is
`src/pyfiji/ij1/xy_writer.py` and the tests are `tests/test_xy_writer.py`.

## 1. The row's answer

`NeedsMechanism` on **`ij.io.SaveDialog`**, which now holds **sixteen labels, thirteen of
them `File ▸ Save As`** — `ij.plugin.filter.Writer`'s eleven
([#449](https://github.com/aseeber/PyFiji/issues/449)), `AVI_Writer`'s one
([#410](https://github.com/aseeber/PyFiji/issues/410)) and this one, plus `XYCoordinates`' in
`Analyze ▸ Tools` ([#408](https://github.com/aseeber/PyFiji/issues/408)), `File ▸ Save` and
`Plugins ▸ Install...`. Both figures are read off `command_survey.live_refusals()` by
`tests/test_xy_writer.py`; the ordinals in `tests/test_command_registry.py`'s queue comments
count two different things and are not a series this arrival extends.

`saveXYCoordinates` is 36 lines and the chooser is its **second statement**:

    Roi roi = imp.getRoi();                                                       :29
    if (roi==null) throw new IllegalArgumentException("ROI required");            :30-31
    SaveDialog sd = new SaveDialog("Save Coordinates as Text...", …, ".txt");     :32

So unlike the two rows above it, the chooser is the whole of what this row waits on: there is
no `GenericDialog` in the class, no second mechanism in front of it on any door, and nothing
below it that needs anything PyFiji lacks. `write_xy_coordinates` is `:37-62` entire and the
reference grades it whole.

**`:30-31` cannot be reached from the menu**, and that is `setup`'s doing rather than an
accident: `:21` returns `DOES_ALL+ROI_REQUIRED+NO_CHANGES`, so `PlugInFilterRunner` answers a
selectionless image with *This command requires a selection* and `run` is never called. The
throw is reachable only by a caller holding the `ImagePlus`, which is what the reference's
`noroi` case is — the one row in the table ij1 answers by raising.

## 2. The fork is not about precision. It is about which class drew the selection

`:48-60` is the entire branching of this class, and the two arms are not one rule at two
precisions:

    if (roi.subPixelResolution()) {                                          :48
        FloatPolygon p = roi.getFloatPolygon();                              :49
        for (i) pw.print(IJ.d2s(p.xpoints[i]*cal.pixelWidth,4) + "\t" + …);  :50-51
    } else {
        Polygon p = roi.getPolygon();                                        :53
        boolean scaled = cal.scaled();                                       :54
        for (i) { if (scaled) … d2s(…,4) … else pw.print(p.xpoints[i] + "\t" + …); }
    }

`subPixelResolution()` is `return subPixel` at `Roi.java:2367-2369`. **Two of ij1's eleven
selection classes override it with a literal**:

    Line.java:654-657        /** Always returns true. */  public boolean subPixelResolution() { return true; }
    PointRoi.java:614-617     the same three lines

And `Line` never writes the field it is overriding. `Line(int,int,int,int)` delegates to the
double form, which opens `super((int)(ox1+0.5), (int)(oy1+0.5), 0, 0)` — the **integer** `Roi`
constructor (`Line.java:27-42`) — so every line in the tree carries `subPixel == false` and
reports `true`. `env.roi.line` is `Straight Line;1,1,12,9;true` beside `env.roi.rect`'s
`Rectangle;3,2,7,5;false`.

The consequence is a file. `line` and `rect` in the reference are the same uncalibrated
16×12 image:

| case | selection | bytes | first line |
| --- | --- | --- | --- |
| `rect` | `new Roi(3,2,7,5)` | 22 | `3⇥2` |
| `line` | `new Line(1,1,12,9)` | 31 | `1.0000⇥1.0000` |

The four decimals are not a precision the line needs — `Line(1,1,12,9)` is whole pixels — and
they are not a calibration, because the image has none. They are the arm. **A selection drawn
with the line tool is written in a different format from one drawn with the rectangle tool,
and nothing on screen says so.**

## 3. And the same four corners, two constructors apart, are two different files

`rect` and `rectint` are the *same outline*: `env.poly.rect` and `env.poly.rectint` are both
`3,2;10,2;10,7;3,7`, and so are `env.fpoly.rect` and `env.fpoly.rectint`. One was built by
`new Roi(3,2,7,5)` and the other by `new Roi(3.0,2.0,7.0,5.0)` — the double constructor, whose
third statement is `subPixel = true` (`Roi.java:186`).

    rect      22 bytes  3⇥2 / 10⇥2 / 10⇥7 / 3⇥7
    rectint   62 bytes  3.0000⇥2.0000 / 10.0000⇥2.0000 / 10.0000⇥7.0000 / 3.0000⇥7.0000

Nothing distinguishes the two selections on screen, in the bounds, in the outline, or in the
calibration. The whole of the difference is which constructor a script used, and the whole of
the consequence is 40 bytes and a format.

## 4. The scaled arm is not the float arm with a multiplier, and the proof is an md5

`:54`'s `cal.scaled()` is `Calibration.java:92-94`, which tests the three pixel sizes **and
the unit string**. So an image whose unit was set to `mm` with both multipliers left at 1.0 is
`scaled()`: the integer arm multiplies every coordinate by exactly one and `IJ.d2s(x*1.0,4)`
writes the plain-integer file with four zeros glued to each number.

**`unitrect`'s md5 is `rectint`'s** — `2791e30f439cacca4bf3595929610e70`, 62 bytes, twice. An
integer rectangle on a unit-only image and a sub-pixel rectangle on an uncalibrated one are
byte for byte the same file, by two routes that share no statement: one multiplies by
`pixelWidth` because `scaled()` said so, the other because the float arm has no test at all.

`unitline` is the control. Its md5 is `line`'s — `72b089588ddadcc85f5ff8cf49006216` — because
the float arm had already multiplied by `pixelWidth`, so setting a unit and no scale **moves
every area row in the table and leaves every line row exactly where it was**.

## 5. `getPolygon` and `getFloatPolygon` are two outlines, not two precisions

`:49` and `:53` are the only statements in this class that ask the selection for anything.
Two methods, **four classes that define one or both, eight implementations in all**:

    Roi.java:558-570          Roi.java:572-593
    OvalRoi.java:317-334      OvalRoi.java:337-339
    PolygonRoi.java:1549-1571 PolygonRoi.java:1575-1596
    Line.java:498-501         Line.java:509-539

Any one case reaches exactly one of the eight, and the twenty-four files between them reach
**seven**. The one they never reach is `Line.getPolygon` — a `Line` answers `:48` with a
literal `true`, so `:53` is unreachable for every line this row will ever be given, and the
only thing that grades that implementation is the env group.

So `env.poly.<kind>` and `env.fpoly.<kind>` record both accessors for all eleven selections,
twenty-two cells covering all eight — every arm of `Roi.getPolygon` and `Roi.getFloatPolygon`
in the pinned tree bar the composite and text families ADR 0007 declines. That is the half of
this reference that outlives the row: it grades `ij1/roi.py`'s outline surface rather than
only this file.

Three of the eleven answer the two accessors with shapes that are not each other:

| selection | `getPolygon` | `getFloatPolygon` |
| --- | --- | --- |
| `oval` | 20 corners of the traced mask | 24 points of an `Ellipse2D` |
| `rectf` | `3,2;11,2;11,8;3,8` — the **integer box** | `3.25,2.5;10.75,2.5;…` — the float bounds |
| `polyf` | `2,1;11,3;6,9` | `2.5,1.5;11.25,3.25;6.75,9.5` |

The oval is the sharpest: `OvalRoi.getPolygon:317-334` hands the mask to a `Wand` and the
outline is a staircase, while `OvalRoi.getFloatPolygon:337-339` builds a `ShapeRoi` from an
`Ellipse2D.Double` grown by `0.0008` on each axis and flattens *that*. Twenty points against
twenty-four, and neither is the other rounded.

`polyf` is the cell that had to be measured rather than guessed, and it is why `Roi.polygon`
exists in this shape. `PolygonRoi` keeps `xpf` **relative to `getXBase()`** and
`getPolygon:1549-1571` rounds the relative value and then adds the **integer** `x` — two
different offsets. With vertices at `2.5, 11.25, 6.75`, a base of `2.5` and an `x` of `2`, ij1
answers `2, 11, 6`; rounding the absolute values answers `3, 11, 7`. PyFiji stores absolute
vertices, so the relative value is reconstructed before it is rounded.

**`float_polygon` answered a line wrongly until this ticket**, and nothing could see it. The
method dispatched on `self.xs` before it dispatched on the type, so a line carrying vertices —
which is every line `roi_decoder` builds — returned its *vertices* where ij1 returns
`x1d,y1d,x2d,y2d` off `bounds`. Its only caller was `roi_scaler`, which refuses `LINE` and
`POINT` three statements above the call (`roi_scaler.py:169`), so the defect had no reader
until `:49` became one.

## 6. What is gated, and it is one absence counted twice

`OvalRoi.getFloatPolygon`'s `ShapeRoi` is the only thing in this row PyFiji cannot do. It
shows up in two places and is one gap:

* the `ovalf` **row** — ten cells, the only gated row of twenty-four;
* `env.fpoly.oval` and `env.fpoly.ovalf` — two cells of the accessor group.

Both ovals are in the second list, and that is itself the measurement:
`OvalRoi.getFloatPolygon` does not read `subPixelResolution()` at all, so an oval built from
ints reaches `ShapeRoi` exactly as one built from doubles does, and the two env cells are byte
for byte identical. What decides whether a *click* reaches it is the constructor, and what
decides what it answers is nothing.

The gate is the port's, not the row's: ij1 wrote all 369 bytes of `ovalf` and the reference
has them, so the cell is a measurement waiting on a mechanism rather than an agreement nobody
took.

## 7. The reader of this format is the same label, one trailing space away, and it runs

`IJ_Props.txt` has both:

    import12="XY Coordinates... ",ij.plugin.XY_Reader      File ▸ Import
    save15="XY Coordinates...",ij.plugin.filter.XYWriter   File ▸ Save As

A trailing space is the whole of what keeps them apart in a registry keyed by label — the
same device `AVI... ` and `Image Sequence... ` use in this submenu — and
`executer.COMMANDS` holds both, one bound to `XY_Reader` and one to `NeedsMechanism`.

The pair is worth more than the collision it avoids. `XY_Reader` parses a two-column text
file of coordinates, and `ij1/xy_reader.py:155` chooses between an integer and a float
`PolygonRoi` by asking whether **every value it parsed is whole**. That is this class's fork
seen from the far end: `:48` decides on the way out by asking which class drew the selection,
and `all_integers` decides on the way in by asking what the numbers look like. So the round
trip is not the identity — a line written by this row comes back as a polyline, and a
rectangle written without a calibration comes back as an integer polygon whose `subPixel` is
false. One of the two rows runs today and it is the reading one.

## 8. `IJ.d2s(n,4)` rounds a decimal spelling where Python rounds a binary value

Every number in every file below goes through one formatter — `:51` and `:57` are this class's
only callers and both pass 4 — so `env.d2s.*` samples it at eighteen values. Seventeen agree.
The one that does not is `5.0E-5`, and the mechanism is exact:

Java's `DecimalFormat` rounds the double's **shortest decimal spelling**, which for this value
is `5.0E-5` — an exact tie at four places, and `df[4]` keeps Java's default `HALF_EVEN`, so
the kept `0` stays and ij1 writes `0.0000`. Python's `format` rounds the *exact binary value*,
which is `5.0000000000000002e-05` and is above the tie, so it writes `0.0001`.

The pair either side of it says that is the whole of the rule rather than a general
disagreement: `2.00005` is a tie in its shortest spelling and *below* it in binary, and both
sides write `2.0000`; `2.00015` is a tie in its shortest spelling and *above* it in binary,
and both write `2.0002` — one by `HALF_EVEN` rounding an odd digit up and one by rounding a
value that is genuinely larger. They agree for different reasons, which is why sampling three
values and not one was worth it.

No coordinate any case in the reference writes reaches the residue: the four calibrations
multiply by 1, 0.25, 0.5 and a third, and none of the 230 graded cells lands on a
fifth-decimal tie. `ij1/ij.py`'s `d2s` docstring already names *"for a value the double cannot
hold exactly … Java's and Python's formatters can differ in the last digit; that is
**unmeasured**"*. It is measured now, and this is the measurement.
