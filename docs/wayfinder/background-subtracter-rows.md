# `ij.plugin.filter.BackgroundSubtracter`, one row, two algorithms, and a door outside ij1

[#411](https://github.com/aseeber/PyFiji/issues/411) — eight hundred and twenty-nine lines of
ij1, twenty-one methods and a second class, behind **a dialog with six widgets and not one
mechanism this port lacks** — and the thing the ticket actually had to build is
`java.awt.Color`.

| row | tier | arg | measured arm | answer |
| --- | --- | --- | --- | --- |
| `Subtract Background...` | specimen-dependent | `(none)` | `rollingBallBackground(ip, 50, …)`, `BackgroundSubtracter.java:198-265` | **runs** |

The module is
[`src/pyfiji/ij1/background_subtracter.py`](../../src/pyfiji/ij1/background_subtracter.py),
the door outside ij1 is
[`src/pyfiji/ij1/java_color.py`](../../src/pyfiji/ij1/java_color.py), and the tests are
[`tests/test_background_subtracter.py`](../../tests/test_background_subtracter.py). The
reference is `background-subtracter-reference.tsv` — **3,105 cells over 603 cases**, measured
under `jjs` with no Fiji running by `tools/background_subtracter_reference.js` and diffed by
`tools/background_subtracter_survey.py --compare`: **3,105 compared, 3,105 agreeing, 0
disagreeing**, with four cases recorded as `RAISED` because ij1 throws on them (§8).

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket, and `docs/wayfinder/fiji-locks.md` §3 records what that classification
cost here — a thirteenth consecutive entry, and the first in which the suppression that keeps
the desktop clear is the same statement as the one arm the reference cannot measure.

## 1. The row runs, and the reason is that nothing in this dialog is a widget

`Rotate... ` stopped at the second statement of its `showDialog` because
`gd.addSlider` needs a `java.awt.Scrollbar` peer metric this port has never measured. This
dialog's six statements are `addNumericField(…, 1, 6, "pixels")`, four `addCheckbox`,
`addPreviewCheckbox`, `addDialogListener` and `addHelp`, and every one of them is built. So
`Process ▸ Subtract Background...` is `runs` and not `NeedsMechanism`, and the two rows
landing one after the other is the clearest statement this project has of what a mechanism
gap actually costs: the same amount of ij1 under the dialog, and a different bucket.

The one thing a click can still stop on belongs to `IJ` and refuses there: a **stack** in
front of the row reaches `IJ.setupDialog`'s *Process all N images?* box, which
`ij1/ij.py:504-510` names. That is `Gaussian Blur...`'s refusal and every other
`PlugInFilter`'s.

## 2. The default RGB click is an HSB round trip, and that is not ij1 code

`run:138-139`:

    if (isRGB && !separateColors)
        rollingBallBrightnessBackground((ColorProcessor)ip, radius, …);
    else
        rollingBallBackground(ip, radius, …);

`separateColors`' static default is `false` (`:51`), so **the default RGB click takes the
first arm**, and `rollingBallBrightnessBackground:170-181` is six lines:

    ip.getHSB(H, S, B);
    ByteProcessor bp = new ByteProcessor(width, height, B, null);
    rollingBallBackground(bp, radius, …);
    ip.setHSB(H, S, (byte[])bp.getPixels());

`ColorProcessor.getHSB:444-456` and `setHSB:583-591` are each a loop around one static of
`java.awt.Color`, and `ij1/converter.py` has named both as absences since #61. **This JRE
ships no source for them**: `C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-…` holds one entry,
`jre`, and no `src.zip`. So `java_color.py` is the third module in this package whose subject
is another implementation rather than ij1 — after `awt_image.py` and `java_random.py` — and
[ADR 0015](../adr/0015-evidence-for-another-implementation.md) governs it: the answer comes
out of the other implementation and is diffed, never modelled.

The `hsb` group is that diff. A lattice of 18 values on each axis (5,832 colours) plus every
grey and every single-channel ramp, 6,856 in all, digested three ways for `H`, `S` and `B`
and a fourth time for the `setHSB` round trip — plus twelve named colours with the raw
`float` triple so a digest failure can be read without re-running anything.

**Three things the two statics do not share**, and each is one statement:

| | `RGBtoHSB` | `ColorProcessor.setHSB` |
| --- | --- | --- |
| divides in | `float` — `((float) cmax) / 255.0f` | `double` — `(float)((H[i]&0xff)/255.0)` (`:586`) |
| converts by | — | `(int)(x*255.0f+0.5f)`, a **round** |
| stores by | `(byte)((int)(hsb[0]*255.0))`, a **truncation** (`:453`) | — |

So the round trip is not the identity, and it cannot be: a truncation out and a round back.
`(3, 21, 39)` comes back `(3, 22, 39)`, and 199 of 256 colours on one diagonal sweep move at
least one level. **An RGB image pays that whether or not the background moved anything**,
which is a cost of this row that has nothing to do with rolling a ball.

`getHSB` also has a `float[]` overload (`:460-474`) that stores each component whole. Two
methods of one name, one of which loses a level per channel, and `:177` calls that one.

## 3. `snapshot()` is what freezes a 32-bit image's display range

The subtract arm writes the source's own `pixels` array (`:225-261`) and never calls
`setPixels`, so it moves no display range and clears no threshold. What moves them is two
statements in two other classes, and neither is in this file:

    FloatProcessor.snapshot:246-247   snapshotMin=(float)getMin(); snapshotMax=(float)getMax();
    ShortProcessor.toFloat:1231       fp.setMinAndMax(getMin(), getMax());

Both getters **cache** what they scan (`FloatProcessor.java:145-148`,
`ShortProcessor.java:248-251`), so the act of asking pins the window at the **pre-filter**
extremes. And `:207-208` takes the float snapshot only when it is going to subtract — so a
32-bit image that has its background *created* rescans afterwards and one that has it
*subtracted* does not. One boolean, two display ranges, arrived at four hundred lines away.

`Plane.range()` is pure and ADR 0007's `Plane` is frozen, so the caching is spelled out in
`rolling_ball_background` where the getter would have done it. The first transcription
omitted it and the reference said so in **37 cells**, every one a `min` or a `max` and every
one on `s16` or `p32` — the two specimens whose processors cache.

What a completed *click* sees is a third statement again: `FINAL_PROCESSING` is in the flags
(`:70`), so `PlugInFilterRunner` calls `setup("final", imp)` and `:76` is
`imp.getProcessor().resetMinAndMax()`. That is where `command-effects.tsv:346`'s
`img.dmin=60000>18` and `img.thr=61259-62009>none` come from.

## 4. The polarity is one disjunction and the offset is the same boolean at three magnitudes

    boolean invert = (invertedLut && !lightBackground) || (!invertedLut && lightBackground);

which is `invertedLut != lightBackground`. The algorithm only ever removes a **dark**
background; a light one is a dark one seen through two negations that may cancel. So an
8-bit image with an inverted LUT and *Light background* ticked is subtracted **exactly as** a
normal image with the box clear — `inv8` is in the specimen list for that one statement, and
deleting the LUT half of the disjunction moves **44 cells**.

The same boolean returns at `:224`, `:235` and `:246` as a rounding offset:

    float offset = invert ? 65535.5f : 0.5f;      // ShortProcessor
    float offset = invert ? 255.5f   : 0.5f;      // ByteProcessor and each RGB channel

The half is the **round** that `(short)`/`(byte)` truncation would otherwise lose; the whole
is the **re-inversion**, folded into the same add so that an inverted subtraction is
`max - (value - background)` without ever spelling `max`. One ternary doing two jobs, and
collapsing it to a plain `0.5f` moves **80 cells**.

The float arm has no offset at all, because it neither rounds nor clamps (`:220-221`).

## 5. A Java integer division of a negative numerator, and Python floors where Java truncates

`makeInterpolationArrays:703`:

    int smallIndex = (i - shrinkFactor/2)/shrinkFactor;

For the first half-block of every row and column the numerator is **negative** — at
`shrinkFactor == 4` and `i == 0` it is `-2` — and Java's `/` truncates toward zero, so the
answer is `0`. Python's `//` floors it to `-1`, which in numpy is not an error but **the last
element of the row**. So a floored transcription reads the wrong end of the shrunken image
for the first two columns of every line and says nothing about it.

It is the largest mutant in the table: **1,531 cells of 3,105**, which is nearly half. The
statement is eighteen characters long.

The same clamp has a second consequence, and it is ij1's own defect — see §8.

## 6. What each design decision is worth

Read off the derivation in `tests/test_background_subtracter.py`, not estimated. One decision
deleted per row, and the count is reference cells that move.

| deleted decision | cells |
| --- | --: |
| the interpolation index divides with Python's `//` rather than Java's `/` | 1531 |
| the shrunken pixel is its block's **mean** rather than its minimum (`:566-574`) | 354 |
| `Math.round` is Python's banker's rounding rather than `floor(x+0.5)` (`:815`) | 301 |
| the corner estimate is averaged over four directions rather than three (`:514-517`) | 216 |
| the paraboloid does not repeat X, 1A and 1B (`:301`, `:306-307`) | 181 |
| the rounding offset is always `0.5f`, never `top+0.5f` (`:224`, `:235`, `:246`) | 80 |
| the curvature slack is `2f` rather than `1.999f` (`:410`) | 58 |
| the polarity is `lightBackground` alone rather than the disjunction (`:201`) | 44 |
| `getHSB` rounds rather than truncating (`ColorProcessor.java:453-455`) | 30 |
| the 3x3 mean sums right to left rather than left to right (`:746`) | 24 |
| the search limit is recalculated at once rather than three iterations later (`:441`) | **0** |

**The zero is reported and not excused.** `:441` sets `recalculateLimitNow = -3` so that
`:443-447`'s `Math.sqrt` bound is recomputed three iterations *after* the slope improves
rather than immediately. The bound is an upper bound however stale the slope that produced it
is, so recomputing at once narrows the search no further and changes no answer: it is a speed
decision, and the table says so. What separates that from a hole is reachability — every
`lineslide` case, every `paraboloid` case and every paraboloid-armed `background` case runs
through the statement, so a decision the reference could not see would have looked the same
and this one is seen and found inert.

**And one literal turned out not to be a decision at all.** `:746` is
`(v1+v2+v3)*0.33333333f`, which reads like `gaussian_blur`'s `0.11111111f` and was first
written down here as its opposite — *eight threes is not a third*. It is: the decimal sits
well inside `0x3EAAAAAB`'s rounding interval, so `np.float32(0.33333333)` and
`np.float32(1)/np.float32(3)` are the same number, exactly as eight ones is a ninth. Two
independently typed truncations in two ij1 classes both land on the reciprocal, for one
reason — eight significant digits is more than a float32's 7.2 — and seven would not have.
The decision beside it is real and is in the table: the sum associates left to right.

## 7. The macro rewrite is unconditional, and a macro's defaults are not a click's

`showDialog:85-94`:

    String options = Macro.getOptions();
    if  (options!=null) {
        Macro.setOptions(options.replaceAll("white", "light"));
        radius = 50;  lightBackground = false;  separateColors = false;
        createBackground = false;  useParaboloid = false;  doPresmooth = true;
    }

Two findings, and the second is the one that moves pixels.

**The rewrite is a bare `replaceAll` over the whole string.** Its purpose is the pre-1.48
keyword — `white` was what this dialog's checkbox used to be called — and it rewrites *every*
occurrence of those five letters, not one token. No key of this dialog takes a string, so
nothing in ij1's own tree can be corrupted by it; the `row` group drives `whitewash` to
record that it becomes `lightwash` anyway. `Rotator.showDialog:141-146` is the only other row
in this port that edits its own options, and that one is guarded by an `indexOf`.

**A macro resets all six parameters to literals**, and one of the six disagrees with its
static: `lightBackground = false` at `:89` where `:50` is
`Prefs.get("bs.background", true)`, which reads **true** on a preference-free JVM. So *Light
background* is ticked for a click and clear for a macro that does not say otherwise, and the
two arms of this row subtract opposite polarities by default.

`:50` is also why `static_light_background()` is a function where the other five statics are
module constants: ij1 reads the key when the class loads, `executer` imports every command
module to build the menu, and `prefs.load` refuses to arrive after a preference has been
served from its default. The read is deferred to the first ask, which is
`RankFilters.__init__`'s ruling on the same key ([#328](https://github.com/aseeber/PyFiji/issues/328)).

## 8. Four cases are `RAISED`, and they are one defect of ij1 with two ways in

`makeInterpolationArrays:704` clamps the small index at `smallLength - 2`, which is **`-1`**
when the shrunken image is one pixel across, and nothing clamps it below zero.
`enlargeImage:671` then reads `sPixels[-1]` and Java throws.

It needs an image thinner than its shrink factor, which needs a radius above 100 on an image
under eight pixels wide. Three of the four cases are `flat8` (6x5) and `tiny8` (5x4) driven
at a shrink factor of 8 on purpose. **The fourth is the interesting one**: `rolling=abc` gives
`getNextNumber` a NaN, `:126`'s veto is `radius <= 0.0001 || gd.invalidNumber()` and a NaN
fails the first test and passes the second — but the field has already been written, so
`run` reaches `new RollingBall(NaN)`, every `<=` against a NaN is false, the last rung is
taken and the shrink factor is 8.

So a mistyped macro on a small image crashes ij1 at a statement three classes away from the
typo, and the port reproduces it: `_idiv`, `_round_half_up` and `_jint` are Java's casts of a
NaN, and `enlarge_image` raises `IndexError` where numpy would have read the wrong pixel.
A raise that reproduces a crash is not a refusal — #366's ruling on `image_stack.get_voxels`,
applied a second time, and `port_barrier.REFUSING_DEFS` does not move for this landing.

## 9. The veto returns before the checkboxes are read

`dialogItemChanged:125-132`:

    radius = gd.getNextNumber();
    if (radius <= 0.0001 || gd.invalidNumber()) return false;
    lightBackground = gd.getNextBoolean();
    …

The five booleans are read **after** the veto, so a rejected radius leaves them at whatever
the last valid pass set — the dialog's widgets and the object's fields are out of step for as
long as the number is bad. `RankFilters.dialogItemChanged:180-190` reads its widgets first and
vetoes afterwards, so the two classes leave different state behind a rejected keystroke, and
the difference is observable through the statics after a cancelled preview.

`0.0001` and not `0`, with no comment: a radius of `1e-5` is refused where `1e-3` is
accepted, and the smallest accepted radius makes `coeff2` 5000 and the ball's
`smallballradius` its `1` floor (`:811-812`).

## 10. `Math.round(8.5)` is 9, and the default click depends on it

`buildRollingBall:815` is `halfWidth = (int)Math.round(smallballradius - xtrim)`. At the
**default** radius of 50 the shrink factor is 4, `smallballradius` is 12.5, `arcTrimPer` is
32 and `xtrim` is `(int)(32*12.5)/100 = 4` — so the operand is exactly `8.5`. Java's
`Math.round` is `floor(x + 0.5)` and answers 9; Python's `round` is banker's and answers 8,
which makes the ball 17 pixels wide instead of 19. **301 cells.**

`xtrim` itself truncates twice — `(int)(arcTrimPer*smallballradius)/100` narrows the product
before the division narrows the quotient — and the two truncations agree at radius 50 and do
not everywhere.

## 11. What is named rather than built

* **The interrupt guards.** `:368`, `:537`, `:539`, `:541`, `:545` and the 100 ms sampling at
  `:605-610`. PyFiji runs a filter on the calling thread; there is no thread to interrupt, so
  they are absent rather than stubbed — `gaussian_blur.py`'s ruling on the same five lines.
* **`IJ.showProgress`** (`:764`). `show_progress` records the fraction, as
  `rank_filters.show_progress` does. The arithmetic is measured: the `npasses` group drives
  all sixteen corners of `setNPasses` at three slice counts, and it records ij1's own
  off-by-one — `DIRECTION_PASSES+2` counts the two `filter3x3` calls as two passes and
  `:291` increments `pass` once for the pair, so a presmoothed paraboloid's progress bar
  stops at `(n-1)/n`.
* **`IJ.register`** (`:109`), which protects the statics from the garbage collector.
* **`Tools.getMinMax`** (`:536`), which is not an absence but a **dead statement**: it scans
  the whole image into a local nothing reads. Transcribed as a comment, the way
  `rotator.setup`'s unread `bitDepth` is transcribed as a field. The name appears once in the
  whole file, which is what `test_tools_getminmax_is_assigned_and_never_read` asserts.

## 12. The one arm no reference here can drive, and it is the oracle's own suppression

`showDialog:112-120` — the six statics written back and
`Prefs.set("bs.background", lightBackground)` — runs only when `Macro.getOptions()` is null.
That is exactly the arm on which `GenericDialog.showDialog:1509-1512` calls `setVisible(true)`
instead of `dispose()`: a modal window on somebody's screen, blocking until they click it,
which is the `desktop` lock and a thing no reference in this tree takes.

So every `row` case runs under macro options, `prefs.keysAfter` is 0, and the click's own
write is graded in `tests/test_background_subtracter.py` against the source. **The
suppression and the unmeasurable arm are the same statement**, which is new: twelve entries
of `fiji-locks.md` §3 have a suppression and an arm it leaves out, and in every one of them
the two are different lines. Here renaming the thread is what makes the arm unreachable, and
saying so is cheaper than a cell nobody measured.

There is a second thing the `prefs.keysAfter` zero buys because of it. On every other oracle
it is a claim that nothing of this desktop was read; here it is *additionally* the witness
that all seventy-seven `row` cases ran under options, because the one that did not would have
written `.bs.background` into the JVM on its way past.

## 13. A negative cell found the one place `macro.set_options` was two methods

`Macro.java` has two `setOptions` and they disagree about the empty string:

    public static void setOptions(String options) {              // :97-103
        if (options==null || options.equals("")) table.remove(Thread.currentThread());
        else table.put(Thread.currentThread(), options);
    }
    public static void setOptions(Thread thread, String options) {   // :105-112
        if (null==thread) throw new RuntimeException("Need a non-null thread instance");
        if (null==options) table.remove(thread);
        else table.put(thread, options);
    }

The one-argument form treats `""` as *no macro*; the two-argument form **stores** it, so
`getOptions()` comes back `" "` and every `get_next_*` goes down the parser and finds
nothing. That is not the same program as a click — a click reads the widget's default and a
macro with no keys reads `Macro.getValue(options, label, defaultText)`.

PyFiji held the one-argument rule for both, and nothing could tell: no caller had ever named
a thread. This oracle does, because `Macro.getOptions` gates on the thread's **name** and a
reference has to install its options on a thread it renamed — and the `row` group's very
first case is the empty options string, which is the shape a recorder writes for a row whose
every parameter is a default. `macro.set_options` now takes a sentinel default rather than
`None`, because `None` is the argument the two-argument form raises on.

A negative cell nobody expects to fire is how a table finds a defect in a class it was not
about.
