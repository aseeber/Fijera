# The row stops at a measurement, and the measurement reaches the rasteriser

[#445](https://github.com/aseeber/PyFiji/issues/445), `Image ▸ Stacks ▸ Label...`,
`ij.plugin.filter.StackLabeler`. The code is `src/pyfiji/ij1/stack_labeler.py`, with one new
key in `src/pyfiji/ij1/prefs.py`; the evidence is
`docs/wayfinder/stack-labeler-reference.tsv` (3,060 cells over 761 cases, built by
`tools/stack_labeler_reference.js` and diffed by `tools/stack_labeler_survey.py --compare`)
and `docs/wayfinder/command-effects.tsv:191`, which a running Fiji recorded long before this
ticket; the assertions are `tests/test_stack_labeler.py`.

> **THE ROW RUNS SINCE [#571](https://github.com/aseeber/PyFiji/issues/571), and everything
> below this line is #445's reading of why it did not.** It is kept rather than rewritten,
> because every measurement in it is still true and §11 is only legible against it. The two
> corrections are: the refusal was **already stale when it was written down** — the measuring
> half of `getStringWidth` landed at
> [#378](https://github.com/aseeber/PyFiji/issues/378), *one day after this module* — and
> §10's *"nothing this ticket can pay"* turned out to understate the rest of the method as
> badly as it overstated the mechanism.

The row **was** a `NeedsMechanism` row on `java.awt.Graphics2D's own rasterisation`, the name
[#335](https://github.com/aseeber/PyFiji/issues/335) created for `Image ▸ Color ▸ Show LUT`.
Read the number of labels on that sentence off `command_survey --pane mechanism` and never
off a comment.

---

## 1. A reader of this class would put the refusal in the wrong method

`Filler.drawLabel` and `HyperStackMaker.labelHyperstack` both refuse on
`ImageProcessor.drawString`, and `StackLabeler` has one of those too, at `drawLabel:249`. It
is not where the row stops. Ninety-one lines earlier, in a different method:

```java
// dialogItemChanged
maxWidth = ip.getStringWidth(getString(size, interval, format));        // :158
```

and `ImageProcessor.getStringWidth` (`ImageProcessor.java:1602-1610`) is **not**
`FontMetrics.stringWidth`:

```java
Rectangle2D rect = getStringBounds(s);
return (int)Math.max(fontMetrics.getStringBounds(s, fmGraphics).getWidth(),
                     rect.getX()+rect.getWidth());
```

The first term is a sum of grid-fitted advances — the number
`fonts.java_string_bounds_width` already computes from
`src/pyfiji/ij1/font_advances.txt`. The second comes from `getStringBounds` (`:1615-1620`):

```java
GlyphVector gv = font.createGlyphVector(fmGraphics.getFontRenderContext(), s);
Rectangle2D rect = gv.getPixelBounds(null, 0.f, -fontMetrics.getDescent());
```

which is the **inked box of the rasterised glyphs**, off the same `BufferedImage` and
`Graphics2D` that `setupFontMetrics:1402-1414` builds under `Java2.setAntialiasedText`. So
measuring the string reaches the same subsystem as drawing it.

That corrects a sentence this repository has been carrying. `ij1/filler.py:495` says, of its
own `drawString` refusal:

> **`fonts.java_string_bounds_width` is not the missing half.** That function measures, and
> `drawString` rasterises.

True — and the implied converse is false. `TextRoi.stringWidth` (`TextRoi.java:544-547`) is
`FontMetrics.getStringBounds` and is measurable; `ImageProcessor.getStringWidth` takes a
maximum with a pixel bound and is not. Two methods, one name, different subsystems.

---

## 2. The count, because an argument about a `max` is worth nothing without one

If the metric term always won, the glyph call would be dead weight and
`fonts.java_string_bounds_width` would be the whole of what this row needs — the refusal
would belong at `drawString` after all. The `width` group is that question driven: four
processor types × four font sizes × thirteen strings = **208 cases**, each recording
`getStringWidth`, both terms of the `max`, `FontMetrics.stringWidth`, the processor's
`antialiasedText` flag, and which term won.

| | |
| --- | --: |
| cases where the metric term wins | 198 |
| cases where the **glyph** term wins | 10 |

The ten are `0`, `00:00`, `00:00:00` and `Text` at 18 px and `Text` at 24 px, on a
`ByteProcessor` and on a `ColorProcessor`. Two clauses decide it, and both are in
`ImageProcessor`:

* `setFont:1572-1573` — `if (font.getSize()>=14 || isMacOSX()) antialiasedText = true;`, so
  nothing below 14 px is antialiased and no case at 7 or 12 px has a glyph term that wins.
* `setupFontMetrics:1406-1407` — *"antialiased text not supported on 16 and 32 bit images"*,
  so a `ShortProcessor` and a `FloatProcessor` never have it either.

**Which leaves 8-bit and RGB at 14 px and up — the default click.** `fontSize` is `18` at
`:19` and every one of the four strings the glyph term wins is one a default click produces.
So a transcription built on the advance table would have been right on 198 of 208 measured
cells and wrong on the ones that matter, which is
`hyper_stack_maker.label_hyperstack`'s argument arriving from the other direction:

> A version without the `drawString` would pass the only reference there is.

Here there *is* a reference that can see it, and it is this table.

### The two ADR 0014 specimens are one of each

`command-effects.tsv:191` drove this row on 64x64x17 8-bit and 96x64x16 16-bit. Both cells'
`img.px` moved, so both reached `ip.drawString` — and the two sit on opposite sides of the
antialiasing split, so the same label is measured by different terms on each. It does not
show on *those two*: a 17-slice stack measures `17 ` and a 16-slice one measures `16 `, and
neither is one of the four. The `listener` group records `maxWidth` at 25 for both.

---

## 3. The refusal is raised inside a listener, and ij1's own dialog swallows it

`dialogItemChanged` is a `DialogListener`, and `GenericDialog.finalizeRecording:1581-1586`
catches whatever one throws:

```java
try { ... dialogListeners.elementAt(0).dialogItemChanged(this, null); }
catch (Exception e) { IJ.beep(); IJ.log("ERROR: "+e+"\nin DialogListener of "+...); }
```

`generic_dialog.notify_listeners` transcribes it and says why: *"a modal dialog covering the
input is worse than a logged error"*. So `stack_labeler`'s raise at `:158` **does not leave
`show_dialog`**. The method returns its flags exactly as ij1's does, with the seven statics
above `:158` written and the three things below it not, and the refusal is a line in
`IJ.logs`.

Three consequences, and the first is the one worth stating plainly:

1. **A driven click visibly stops two methods later**, at `drawLabel:201` — which is
   `ip.getStringWidth(s)` again. Same mechanism, same `_refuse`, different statement. A
   click through the menu never gets there, because `MENU_GAPS` answers before `Executer`
   builds the class; the distinction matters to the survey and to anything that drives the
   class directly.
2. **`port_barrier --method StackLabeler.showDialog` reads `refuses` with 270 refusals
   behind it**, none of them this module's — the walk reaches them through `GenericDialog`.
   A static reachability walk cannot see a `try/except`, so that verdict is right about the
   barrier and says nothing about where the row stops. `tools/port_barrier.py:1817` records
   the whole per-method reading.
3. **`:149`'s veto is the one path past `:158` that does not refuse there.**
   `if (gd.invalidNumber()) return false;` is set by `getNextNumber` and by nothing else, so
   only the three *numeric* fields can trip it — `Starting value:` and `Interval:` are
   string fields whose `Tools.parseDouble` answers NaN in silence. The reference drives
   both: `opt=17` types `abc` and `xyz` into the string fields and ij1 reaches `:164`
   anyway.

---

## 4. `Math.floor(NaN)` is `NaN` and `(int)NaN` is `0`, and the test found it

`opt=17` is also where this transcription was wrong, and the way it was wrong is worth
recording because nothing in the reference could have shown it.

`getString:255` is `int itime = (int)Math.floor(time)`, and `time` is
`start + (index+1-firstFrame)*interval` — both terms from `Tools.parseDouble` on a free-text
field. Typed `abc`, `time` is `NaN`. In Java `Math.floor(NaN)` is `NaN` and JLS §5.1.3
narrows it to **0**. The first draft of this module wrote `int(math.floor(time))`, and Python
raises `ValueError` at both halves.

It did not show as a failing cell, because `finalizeRecording` swallowed the `ValueError`
and logged it — so the survey saw `show_dialog` return, saw the same statics, and agreed on
every graded cell. What caught it was `tests/test_stack_labeler.py`'s assertion that the
*refusal* is what gets logged on that path. **A swallowed exception makes a whole class of
error invisible to a cell-by-cell diff**, which is this row's second reason to have a test
file that asserts the refusal rather than only the numbers.

Every narrowing in the module now goes through `image_plus.java_int_cast` — the shared door
[#408](https://github.com/aseeber/PyFiji/issues/408) created and
[#390](https://github.com/aseeber/PyFiji/issues/390) took — and `_java_floor` is the
`Math.floor` beside it, three lines whose whole job is to pass NaN and both infinities
through.

---

## 5. The reading `macro-fork.tsv` asked for

`docs/wayfinder/macro-fork.tsv:191` records this row with
`structural:macro-running@StackLabeler.showDialog:59`, both arms `unread`, verdict
`one arm of two`. `showDialog:59-76` is:

```java
if (IJ.macroRunning()) {
    format = NUMBER; decimalPlaces = 0; interval=1; text = ""; start = 0;
    useOverlay = false; useTextToolFont = false;
    String options = Macro.getOptions();
    if (options!=null) {
        if (options.indexOf("interval=0")!=-1 && options.indexOf("format=")==-1)
            format = TEXT;
        if (options.indexOf(" slice=")!=-1) {
            options = options.replaceAll(" slice=", " range=");
            Macro.setOptions(options);
        }
    }
}
```

**`IJ.macroRunning()` is the bare field** (`IJ.java:69, 434-436`), set only by `IJ.run`,
`IJ.runMacro` and `IJ.open` (`:324`, `:1957`, `:1983`, `:2380`). `Macro.setOptions` does not
set it — measured before this table relied on it. A `GenericDialog` suppresses itself on
`Macro.getOptions()!=null`, which is a different question, so a scripted click that sets only
the options string gets a silent dialog and **no reset**. The reference forces the field by
reflection and drives five options strings on both arms.

The reading, in one sentence: **the two arms are identical whenever the options string names
every key, and part only where the reset writes something the listener does not overwrite.**

| options | `macroRunning` true | false |
| --- | --- | --- |
| every key present | — identical on all fifteen fields — | |
| ` interval=0 starting=0 ` | `format` = TEXT | `format` = the session's |
| ` slice=3 interval=1 ` | options become ` range=3 `, `firstFrame` 3 | options untouched, `firstFrame` 1 |

The last row is the sharpest: `:71-74` **writes back to `Macro.setOptions`**, so the rewrite
is visible to every later `getNext*` on the thread and to anything that reads the options
after the row. `command-effects.tsv:191` was recorded through `IJ.run(command, options)`, so
its cell is the reset arm — which is also why its `useOverlay` is false and its `img.px`
moved.

---

## 6. The width is measured against a label the row never draws

`:157-158` is `int size = defaultLastFrame;` then `getString(size, interval, format)`. The
widest label a click ever draws is `getString(image-1, ...)` at `image == getStackSize()` —
**one interval lower**. At seventeen slices both spell two digits and nothing shows. At ten:

| | string | width at 18 px, 8-bit |
| --- | --- | --: |
| what `:158` measures | `10 ` | 25 |
| the widest label drawn | `9 ` | 15 |

and `drawLabel:232` is `xloc = format==LABEL?x:x+maxWidth-textWidth`, a right-alignment
against that maximum. So every label on a ten-slice stack sits 10 px further right than the
widest of them needs. The `ten` specimen exists for this cell.

### A second off-by-three-statements that turns out to be invisible

`zeroFill` pads to `fieldWidth`, and `dialogItemChanged` assigns `fieldWidth` at `:159-163`
— **below** the `:158` that calls `getString`. `fieldWidth` is a plain `private int` with
Java's zero default and the instance is new per click, so the measuring call pads to nothing.

It makes no difference, and that is a measurement rather than a concession: `zeroFill` only
ever inserts digits, and every digit in Arial advances by the same amount. `0001` and `1.0 `
are 40 px and 30 px in the `width` group; four digits is four digits. A face with
proportional digits would make it visible immediately, which is why it is written down here
rather than left as a thing that happens to work.

---

## 7. What the six formats actually spell

The `strings` group is 288 cases — eight states × six formats × six indices — and four of
its readings are worth lifting out.

**An hourly interval labels every frame identically in `00:00`.** `:270` is
`pad((int)Math.floor((itime/60)%60))+":"+pad(itime%60)`, and `itime/60` is already integer
division, so `Math.floor` does nothing and `%60` throws the hours away. At a 3,600-second
interval every one of seventeen slices reads `00:00 `. `HOUR_MIN_SEC` one arm down has the
hour and does not; at a 90-second interval and index 999 the two read `58:30 ` and
`24:58:30 `.

**`pad` widens to two characters and only two** (`:291-295`) — a length *test*, not a loop —
so `HOUR_MIN_SEC` past 99 hours stops lining up and a negative number comes out `-5` rather
than `-05`.

**`NUMBER` and `ZERO_PADDED_NUMBER` put the text on opposite sides.** `:261` is
`IJ.d2s(time,decimalPlaces)+" "+text` and `:267` is `text+" "+str`, so the same empty text
gives `"0 "` for one and `" 0"` for the other: a trailing space on every plain label and a
leading one on every padded label.

**Zero padding turns itself off at a fractional interval.** `:263-266` only calls `zeroFill`
when `decimalPlaces==0`; otherwise the arm is `IJ.d2s`. So ticking *0000* and typing `0.25`
into *Interval* silently stops padding, and `decimalPlaces` is read from the **typed text**
of that field (`:144-148`, `str.indexOf(".")`) rather than from a number.

**And `LABEL` has two different failures.** `:281-285` guards
`0<=index && index<getStackSize()`; out of range is the literal `"void"`, and a slice with no
label is `"null slice label (n)"` with the *one-based* number. Underneath,
`ImageStack.getShortSliceLabel:281-293` cuts at the first newline and strips a four-character
extension **whose last character is not a digit** — so `plane1.tif` becomes `plane1` and
`x.tif4` stays whole.

---

## 8. `getRange` and the hyphen that is not a sign

`:115` is `Tools.split(gd.getNextString(), " -")`, and every character of the delimiter set
is a delimiter in its own right. Measured:

| typed | result |
| --- | --- |
| `1-17` | 1, 17 |
| `1 - 17` | 1, 17 |
| `-4` | **4**, 17 — the hyphen is a delimiter, so a negative bound is not expressible |
| `2-5-9` | 2, 17 — three tokens, and `:117`'s `length==2` rejects the second |
| `9-3` | 1, 17 — inverted pairs are **discarded**, not swapped (`:123-126`) |
| `0-99` | 1, 17 — each bound clamped separately (`:121-122`) |
| `2.7-8.9` | 2, 8 — `(int)` truncates toward zero |
| `abc` | 1, 17 |
| *(empty)* | `ArrayIndexOutOfBoundsException` at `:116` |

The last one is ij1's, it is reachable because the field is free text, and it is the
reference's one `RAISED` outcome. `9-3` is worth naming because `Specify...` and
`Substack Maker` both swap where this one throws the range away.

---

## 9. Three smaller readings

**The selection seeds off a *clipped* rectangle.** `showDialog:50-51` reads
`imp.getProcessor().getRoi()`, which is `ImageProcessor.setRoi(int,int,int,int)`'s answer
(`:855-880`) and **intersects with the image**. A selection two pixels down and ninety tall
on a 64-pixel image has bounds `1,2,20,90` and a clip rectangle of `1,2,20,62`, and
`fontSize = (int)((roi.height - 1.10526)/0.934211)` then gives 65 where the unclipped bounds
would have hit the 80 ceiling. The two constants appear once each in `StackLabeler.java` and
nowhere else in ij1 with a comment; `stack_labeler.ROI_FONT_OFFSET` and `ROI_FONT_SCALE` name
them so a reader can tell a transcription from an invention. The guard at `:52` is *strictly
smaller in either axis*, so a full-size selection and no selection at all take the same arm.

**`updateIndex` is a rescale where a reader would expect a lookup — and it agrees anyway.**
`:190-193` multiplies the flat index by frames-over-planes and truncates, so on a 2/3/4
hyperstack of 24 planes indices 0-5 all answer 0 and 6-11 all answer 1. `drawLabel:214-218`
then reads `convertIndexToPosition`'s frame two statements later off the same image, and the
obvious worry is that the two drift. They do not: `getStackIndex` walks channel fastest, so
plane `n+1` is in frame `n//(c*z) + 1`, and `int(n*t/(c*z*t))` **is** `n//(c*z)` whenever
`getStackSize()` is the product. The reference records both columns for every specimen and
they agree on **24 of 24** hyperstack cases. ij1 permits a stack whose dimensions do not
multiply out and nothing in this tree builds one, which is where the two would part.

`hyperz` is the specimen that shows what `isHyperStack()` costs: 1 channel, 5 slices, 1 frame
is `getNDimensions()==3` (`ImagePlus.java:1296-1297` counts only axes above 1), so it is
**not** a hyperstack — `run:171` never calls `updateIndex` for it and `showDialog:82-83`'s
`getNSlices()` arm is unreachable through a click. The same reading
`z_axis_profiler.z_axis_profile_shape` records one class over.

**A virtual stack is the one image this row will not walk.** `setup:42` is
`flags += virtualStack?0:DOES_STACKS`, so the runner hands `run` a single plane and the
method loops the whole stack itself (`:172-179`); `:40` has already forced the static
`useOverlay` true, and nothing puts it back — so labelling a virtual stack and then a
resident one labels the second into an overlay. `image_stack.Stack.is_virtual` is ij1's
base-class `false` and nothing in `src/pyfiji` answers otherwise, so the survey's
`_make_virtual` is a double for that one predicate —
`tools/pfr_reference.js`' argument, narrowed.

---

## 10. What the reference could not drive, and what `--compare` costs

**1,305 of 3,060 cells are gated, over four reasons and not one.**

| gate | cells | why |
| --- | --: | --- |
| the `width` group | 1,248 | the refusal itself |
| `listener.maxWidth` | 19 | `:158` |
| `listener.fieldWidth` | 19 | `:159-163` |
| `listener.prefs.labelFormat` | 19 | `:164` |

The other **1,755 cells are compared and 1,755 agree.** Three arms were not driven at all
and each is named rather than assumed:

* **the `useTextToolFont` arm of `:150-151`**, which needs `TextRoi.getDefaultFontName` and
  `getDefaultFontStyle`. The static is forced false by `:66` on every macro-driven click, so
  reaching it needs a ticked checkbox and the `desktop` lock.
* **the overlay arm of `:220-243`**, which needs `ij.gui.TextRoi`'s four-argument constructor
  and `setNonScalable`. Below `:201`, so no input reaches it.
* **`drawLabel:202-210`'s automatic colour**, which measures the mean over
  `(x, y-fontSize, maxWidth+textWidth, fontSize)` — a rectangle whose width is the sum of
  *both* refused measurements. `toolbar.FOREGROUND_COLOR` and `image_statistics.get_statistics`
  are both committed; the rectangle is not. Worth naming because `color` is an instance field
  set on the first slice, so whichever colour slice 1 asks for is the colour of the whole
  stack.

### What is still owed

Nothing this ticket can pay. The row turns green the day `java.awt.Graphics2D's own
rasterisation` lands, and when it does, all three of `:158`, `:201` and `:249` come with it —
they are one mechanism at three statements. The `width` group is already the shape a
transcription of `getStringWidth` would be graded against.

---

## 11. What it actually cost, and the four reasons the paragraph above was wrong

[#571](https://github.com/aseeber/PyFiji/issues/571). The row runs; both digests of
`command-effects.tsv:191` reproduce through `Executer` on the first attempt after the last
of the four was fixed. The escrow in §10 fell from **1,305 cells to 315**, and the 315 are
not the mechanism — they are 7 px, which `font_advances.txt` and `glyph_ink.txt` start
above. The `width` group is **1,248 cells, 936 compared, 936 agree**, which is the first
time anything has graded `getStringWidth` outside `ij.plugin.ScaleBar`'s 144 combinations.

**§10's last paragraph was right about the shape and wrong in both directions.**

*Too pessimistic about the mechanism.* "The row turns green the day the rasterisation lands"
read as a future tense and was a past one. `image_processor.get_string_width` was built at
#378 and `image_processor.draw_string` at #563, so this module raised a sentence whose
subject was in the next file for a hundred and ninety tickets. Nothing caught it because
`claim_audit` **exempts a claim whose row is in `MECHANISM_GAPS`** — the audit that exists to
find a stale sentence is switched off for exactly the rows whose sentences nothing else
re-reads. #562 found that exemption inheriting three sentences at once; this is a fourth and
the oldest, and it is the general lesson of this ticket: *a refusal is only audited once it
stops refusing.*

*Too optimistic about the rest of the method.* "All three of `:158`, `:201` and `:249` come
with it" is true of those three statements and says nothing about the forty-eight between
them. Four things had to be built or fixed.

### 11.1 The committed cell draws at **15 px**, and 18 is the size it never draws

`StackLabeler.java:19` is `private static int fontSize = 18`, and #563 put 18 in
`glyph_pixels.txt`'s grid for that reason, naming this row. But `showDialog:50-55` reseeds
the three statics off `imp.getProcessor().getRoi()` whenever the selection is smaller than
the image, and **both** specimens' `pre_` columns carry `roi=32,32,16,16`:

| | |
| --- | --: |
| `(int)((16 - 1.10526)/0.934211)` | 15 |
| the `seed` group's cell for `roi=32,32,16,16` | `fontSize = 15` |

That number was sitting in this reference's own §9 the whole time. The atlas grew a fifth
size (`tools/glyph_pixels_reference.js:122`), and re-running the oracle rewrote the other
four byte for byte — checked by running `--measure` unchanged *first* and finding `git diff`
empty, which is the reproducibility the ticket asked for.

**And 15 is below `:246`'s threshold and above `:200`'s.** `drawLabel:246` is
`ip.setAntialiasedText(fontSize>=18)`; `ImageProcessor.setFont:1572-1573` is
`if (font.getSize()>=14) antialiasedText = true`. So between 14 and 17 px inclusive the label
is **measured antialiased and drawn binary** — #563's *"the width does not follow the arm"*,
found there on 116 right-justified reference rows and here deciding a committed digest.

### 11.2 The contrast block is dead on the install this repository measures

`drawLabel:202-210` is the half #563 called genuinely untranscribed, and its gate is
`(color.getRGB()&0xffffff)==0` — *the foreground is black*. `Toolbar.java:102` is
`Prefs.getColor(Prefs.FCOLOR, Color.white)` and `docs/wayfinder/ij-prefs-fixture.txt:155`
records `fcolor=\#FFFFFF` on the Fiji that took `command-effects.tsv`. So on every click
this repository can grade the colour is **white**, the mean over
`(x, y-fontSize, maxWidth+textWidth, fontSize)` is never taken, and the rectangle whose
width is the sum of *both* measurements is never built.

It is transcribed anyway, and the reason is the gate: a preference, not a property of the
row. A user who has clicked the colour picker black reaches it on the next click, and
`color` is an instance field assigned on slice 1, so whichever colour slice 1 asks for is the
colour of the whole stack.

### 11.3 A defect in `image_processor.color_value`, and specimen b is the only input that finds it

`ShortProcessor.setColor:990`'s first arm is `if (bestIndex>0 && getMin()==0.0 &&
getMax()==0.0)`. The port tested `plane.dmin is None and plane.dmax is None` — *the display
range was never set* — on the reading that `range()` answers a scan for 16- and 32-bit so the
literal test had to be on the fields. That is true of where the number comes from and false
of what the number is: ij1's `getMin()` **is** that scan (`ShortProcessor.java:248-250`,
`if (!minMaxSet) findMinAndMax()`), so the arm is taken when the image is all zeros, not when
nobody has set a range. The old test was wrong in both directions, and the message beneath it
said *"no PyFiji caller reaches it"*.

`drawLabel:245` is the caller that reaches it, and specimen b is the input: 16-bit, pixels,
no explicit range, white ink. The port refused where ij1 draws.

**The fix exposed a second fact the digest then pinned.** With the arm corrected, white maps
through `:999` to `getMax()` — and the right `getMax()` is **65535**, the whole stack's, not
slice 1's 62999. `ImageStack.getProcessor:329-330` stamps the stack's stored range onto every
per-slice processor, and the reference's precondition gets it by *saving the specimen to a
TIFF and reopening it* (`command_effects.js:2200`). A suite that built the specimen from an
array without `set_display_range(60000, 65535)` reproduces specimen a exactly and misses
specimen b by every label pixel.

### 11.4 The 315 cells left are a missing row of a table, not a missing subsystem

`showDialog:53-55` floors the seeded font size at **7**, and both measured tables start at 9.
So the 52 `width` cases at 7 px (312 cells) and the three tail fields of `listener` `opt=9`
(whose option string is ` font=7 `) are held by `stack_labeler_survey.GATED_SIZES` — one
reason where §10 had four, and a reason that names the **asset** rather than the mechanism.
Widening it is `tools/roi_bounds_reference.js` and `tools/glyph_ink_reference.js`, which is
two assets and two surveys' pins, and is not what this ticket bought.

`GATED` and `GATED_FIELDS` are now empty dicts rather than deleted, because `compare` prints
both censuses and *a gate that is not printed is a gate nobody re-examines* — an absent dict
and an empty one read differently to the next person who needs one.
