# `ij.plugin.filter.RankFilters`, ten rows across two submenus

What [#328](https://github.com/aseeber/PyFiji/issues/328) found building
`ij/plugin/filter/RankFilters.java`. The reference is
[`rank-filters-reference.tsv`](rank-filters-reference.tsv) — 459 rows measured from
`ij-1.54p.jar` by [`tools/rank_filters_reference.js`](../../tools/rank_filters_reference.js)
with **no Fiji running and no file opened** — and
[`rank-filters-env.tsv`](rank-filters-env.tsv) records the run's own conditions.
[`tools/rank_filters_survey.py`](../../tools/rank_filters_survey.py) `--compare` diffs
PyFiji against every answerable cell; [`tests/test_rank_filters.py`](../../tests/test_rank_filters.py)
defends the same claims off the committed file.

| | before | after |
| --- | --- | --- |
| rows this class backs that are answered | 0 of 10 | **10 of 10** — 9 run, 1 refuses |
| new mechanism names the ten refusals cost | — | **0** |
| `ij/plugin/filter` classes transcribed | 5 | **6** |
| reference rows | — | **459**, in 12 groups over 9 specimens |
| cells agreeing with ij1 | — | **all of them, first run** |
| backlog rows | 315 | **306** |
| rows still somebody's to build | 266 | **256** |

The ten are `Process ▸ Filters ▸` **Mean...**, **Minimum...**, **Maximum...**,
**Variance...**, **Median...**, **Top Hat...** and **Show Circular Masks...**, and
`Process ▸ Noise ▸` **Despeckle**, **Remove NaNs...** and **Remove Outliers...**. Two
submenus and one class, which is why [#142](https://github.com/aseeber/PyFiji/issues/142)'s
ticket unit made this a class ticket rather than two submenu ones.

## 1. Two arms are transcribed and not measured, and both would have taken the desktop

The reference calls nine of the eleven arms of `setup` and every public `rank` door. It
does **not** call two, and the omission is deliberate:

* `showMasks()` (`:919-936`) ends in `new ImagePlus("Masks", stack).show()`.
* `setup`'s wrong-depth arm (`:95`) and its else arm (`:104`) call `IJ.error`, which with
  no macro running is `IJ.showMessage` → `new MessageDialog(...)`.

`tools/fiji_locks.py --census` is the authority on which instruments take the `desktop`
lock, and an oracle that opened a window would have joined that list — so
`rank_filters_reference.js` would have stopped being runnable by an unattended session at
all. `docs/agents/measuring.md`'s rule is that a hazard written down is not a hazard
prevented; leaving the two calls out of the script is the prevention.

**And one of the two was measured anyway, by the other reference.** `command-effects.tsv`'s
cell for `Process ▸ Noise ▸ Remove NaNs...` is

```
wins=Results|Log; log=RankFilters: "Remove NaNs" requires a 32-bit image
```

because ADR 0014's harness drove that row on an 8-bit specimen and ij1 took `setup`'s
wrong-depth arm. So the arm the purpose-built reference had to leave out is the arm the
*effect* reference recorded, character for character — including the quotes inside the
message — and `test_the_wrong_depth_arm_is_an_error_and_not_an_exception` asserts the same
string from PyFiji's end. Worth reading beside
`tests/test_gel_analyzer.py::test_this_is_the_one_built_row_whose_cell_the_instrument_cannot_check_at_all`,
which this row joins as the ninth: a cell whose keys `PRODUCED` cannot answer is not an
unevidenced row, and here the two references cover for each other exactly where each is
blind.

**PyFiji can build both**, which is the part worth separating from the evidence. `ij.IJ.error`
records into `logs` and `last_error_message` rather than drawing (`ij.py:794-826`), and
`ImagePlus.show` goes through `show_listener`. So the absence is in what was measured, not
in what runs, and `test_show_circular_masks_paints_the_kernel_it_computes` closes half the
gap the honest way: it rebuilds each of the 99 slices from `make_line_radii`, which *is*
measured, and asserts the painting against that.

## 2. The pricing, row by row

| row | argument | what it needed beyond the filter | answer |
| --- | --- | --- | --- |
| `Mean...` | `mean` | nothing | runs |
| `Minimum...` | `min` | nothing | runs |
| `Maximum...` | `max` | nothing | runs |
| `Median...` | `median` | nothing | runs |
| `Despeckle` | `despeckle` | **no dialog at all** (`:117-119`) | runs |
| `Remove NaNs...` | `nan` | `gd.addHelp`, already built | runs |
| `Variance...` | `variance` | `ContrastEnhancer` on 16- and 32-bit | runs; restretches since [#358](https://github.com/aseeber/PyFiji/issues/358) |
| `Top Hat...` | `tophat` | the same, plus two checkboxes | runs; restretches since #358 |
| `Show Circular Masks...` | `masks` | an `ImageStack` and a window | runs |
| `Remove Outliers...` | `outliers` | **`gd.addSlider` twice, and the second one's bound** | runs since [#556](https://github.com/aseeber/PyFiji/issues/556) |

> **ALL TEN RUN AS OF [#556](https://github.com/aseeber/PyFiji/issues/556), AND THE LAST
> ONE COST TWO MECHANISM NAMES RATHER THAN NONE.** The section below is kept as written,
> because what it got wrong is worth more than what it got right and §4a records which was
> which. In one line: `GenericDialog.addSlider` landed at
> [#545](https://github.com/aseeber/PyFiji/issues/545) and this row **did not move**,
> because the clause this section calls *"named in the sentence but not as the mechanism"*
> was the clause that bound it; the mechanism was re-filed onto `ImagePlus.getRawStatistics`
> and built eleven tickets later, five statements of `ij1/image_plus.py`.

**One refusal, and it costs no new name.** `Process ▸ Math ▸ Gamma...` declared
`GenericDialog.addSlider` in `command_survey.MECHANISM_NAMES` for
[#307](https://github.com/aseeber/PyFiji/issues/307), and `Remove Outliers...` wants the
same widget twice — `gd.addSlider("Radius:", 0.5, 25, radius, 0.5)` at `:127` and
`gd.addSlider("Threshold:", 0, maxValue, lastThreshold)` at `:132`. So ten rows cost zero
mechanism names, which no ticket in this queue has managed before. Counted the way those
tickets counted, refusals against names: #288's **eight** refusals cost four, #305's
**seven** cost four, #307's **three** cost two, and this one's **one** costs none.

It is worth being exact about what is missing, because the row's *arithmetic* is here and
measured: the reference's `outliers` group is 24 rows of `rank(ip, 2, OUTLIERS, which,
threshold)` over four specimens, both polarities and three thresholds, and PyFiji agrees
with every cell. What the row cannot do is **ask for its two numbers**. The threshold
slider's upper bound is `imp.getRawStatistics().stdDev` (`:128-131`), an
`ij.process.ImageStatistics` nothing in `ij1/` built when #328 wrote this — named in the
sentence but not as the mechanism, because #290's ruling is that the name has to be a node
a walk of ij1's class graph can find and `addSlider` is the one that decides the row.

**That ruling is now load-bearing rather than merely defensible**, because
[#358](https://github.com/aseeber/PyFiji/issues/358) built `image_statistics` and the row
still refuses. Had the mechanism been filed as `ij.process.ImageStatistics`, #358 would
have retired a name the row it was filed against still cannot use, and the mechanism
queue's number would have turned green on a row that does not run. `getRawStatistics` is
`ImageStatistics.getStatistics(ip, AREA+MEAN+STD_DEV+MODE+MIN_MAX, null)`, whose
`STD_DEV` bit is one of the two `image_statistics` fills unconditionally — so the *bound*
is reachable today and the slider is still not.

### 2a. What the ruling actually cost, measured at the landing

[#556](https://github.com/aseeber/PyFiji/issues/556) built the door and `Remove
Outliers...` runs, so the two paragraphs above can be graded rather than argued with.

**The ruling was right and the sentence that applied it was not.** #290 says a mechanism
name must be a node a walk of ij1's classes can find; `addSlider` is such a node and
`getRawStatistics` is *also* one, and nothing in the ruling preferred the widget. What
chose the widget was that it was the obstacle the reader met first. So the defect is one
level below #290: **between two findable nodes, a refusal should name the one the row
cannot get past, and *first* is not that test.**

**And the two obstacles cost wildly different amounts, in the direction nobody would have
guessed from the sentence.** The slider was a *measurement* — nobody had run
`tools/awt_dialog_peers.js` over a `java.awt.Scrollbar`, and #545 cost a jjs round, 89 new
rows of `docs/wayfinder/awt-peer-metrics.tsv` and an `ipadx` term with a recursion in
`arrange_grid`. The door was a *transcription*: five statements of `ij1/image_plus.py`,
every part of which was already here, exactly as this section's own prose said. So the
refusal named the expensive obstacle and the cheap one bound the row, and #545's rule —
*an absent measurement is expensive and an absent transcription is not* — explains why
eleven tickets separated them.

**The bound was exact over the pair and not over either commit.** `addSlider` carried five
labels; #545 freed three and #556 freed the other two. A queue entry's label count is an
upper bound on what retiring it frees *on that commit* and an exact count of what it frees
eventually, which is the one statement about that number this project could not make until
a split entry's second half landed.

The threshold slider's span is what the door buys, and it is now asserted on a measured
number rather than described: `g8`'s standard deviation is `57.70642725062561` and `g16`'s
is `1441.2803581010269` (`docs/wayfinder/histogram-reference.tsv`, the `plot` group), so
`max(lastThreshold*2, stdDev)` takes the **literal** arm on the 8-bit specimen and the
**statistics** arm on the 16-bit one. One specimen either side of `:130`'s `if`, which is
why `tests/test_rank_filters.py` drives both.

### The two that refuse *after* doing their work

`Variance...` sets `FINAL_PROCESSING` in `setup` (`:83`) and `Top Hat...` sets it in
`dialogItemChanged` unless *Don't subtract* is ticked (`:191-196`). The runner then calls
`setup("final", imp)` (`plugin_filter_runner.py:433`), whose whole body is

```java
if ((ip instanceof ByteProcessor) || (ip instanceof ColorProcessor)) return;
new ContrastEnhancer().stretchHistogram(ip, 0.5);
```

**The early return is why these are built rows.** An 8-bit or RGB image stops at `:844` and
the row is complete.

> **CORRECTION (#358).** This section used to end: *"a 16- or 32-bit image reaches `:845`
> and refuses, with the filtered pixels already in place and the sentence naming a display
> restretch rather than a filter."* That was true when #328 wrote it and it is not true
> now — [#358](https://github.com/aseeber/PyFiji/issues/358) transcribed
> `ij.plugin.ContrastEnhancer`, so `rank_filters.set_display_range` calls
> `stretch_histogram_ip(plane, 0.5)` and the two rows complete on all four pixel types.
>
> The **reason** the absence was a raise at the site rather than an entry in `MENU_GAPS`
> outlives the absence, and it is why the retirement cost these rows nothing:
> `MENU_GAPS` would have priced a whole row at a display range, and the two rows would
> then have been `NeedsMechanism` in the backlog until #358 landed rather than `runs`
> from #328. `Gaussian Blur...`'s arrangement at `ij.setup_dialog` is the same shape and
> is still an absence.
>
> The door #358 grades is the two-argument overload this quotation calls —
> `docs/wayfinder/contrast-enhancer-reference.tsv`'s `stretch2` group is 36 rows of
> exactly `new ContrastEnhancer().stretchHistogram(ip, saturated)` over twelve specimens,
> and `tests/test_rank_filters.py`'s
> `test_the_two_final_processing_rows_restretch_where_the_early_return_does_not_fire` is
> what says *this* caller reaches it with *that* argument.

## 3. `minMaxOutliersSign` is one `float` answering three different questions

There is no minimum in this class. `:253` sets the sign to `-1` for `MIN` and `OPEN`,
`:673`'s comparison is `cache[p]*sign`, and `:541` puts the answer back through
`max*sign` — so a minimum is a maximum of negated values and the two share every line of
code. The same field then carries two more decisions:

```java
if (filterType == OUTLIERS)
    minMaxOutliersSign = (ip.isInvertedLut()==(whichOutliers==DARK_OUTLIERS)) ? -1f : 1f;
if (filterType == TOP_HAT) {
    boolean invertedLut = ip.isInvertedLut();
    boolean invert = (invertedLut && !lightBackground) || (!invertedLut && lightBackground);
    minMaxOutliersSign = invert ? 1f : -1f;
}
```

Both are XORs against `isInvertedLut()`, which is why `inv8` is a specimen: a grey ramp and
its reverse hold the *same pixels*, so the LUT cannot ride in `in_md5` and is a column of
its own. The reference's `lut` group measures the boolean on all nine specimens and the
`outliers` and `tophat` groups then walk all four corners of each XOR.

**`isInvertedLut` is not a reversal test**, which reading the name would get wrong
(`ImageProcessor.java:299-318`). It scans for an *ascending step* and calls the LUT
inverted when there is none — so a flat LUT is inverted, and a ramp whose only ascent is in
its last step is inverted too, because the loop stops at `i<255` and never reads entry 255.

## 4. Mean and variance are a running sum, and the order is the answer

`getAreaSums` runs **once per line** (`:545`); every x after that is `addSideSums`
(`:561`), which subtracts the column that left and adds the column that arrived, per kernel
line, into a local `double` pair that reaches `sums` once at the end. The accumulator is a
`double` and the inputs are `float`, so recomputing the area sum at each x gives the same
*value* and a different *double*.

Replacing `addSideSums` with a fresh `getAreaSums` moves **21 cells** of the reference —
`test_the_running_sum_is_carried_along_x_and_not_recomputed` is that experiment, run
against the committed table so it stays true of the tree rather than of one session.

**And the specimen chosen to catch it is not the one that does.** `wide32` was built for
this — 1e7 beside 1.0, so that a running sum has had 1e7-sized terms added to and
subtracted from it by the time it reaches x — and it moves nothing, because 1e7 and 1.0
are both exactly representable and the terms cancel exactly. The 21 cells are `f32`'s and
`nan32`'s. What the running sum needs to become visible is not a wide *range* but a wide
range of **fractions**: `f32` carries 0.1 and 0.25 beside 1e6, and a tenth added to a
million and taken away again does not come back. The specimen list is kept as it is, with
this written down, because a specimen that was expected to discriminate and does not is
worth more as a record than as a deletion.

Variance then takes the cancelling form (`:570`)

```java
float value = (float)((sums[1] - sums[0]*sums[0]/kNPoints)/kNPoints);
if (value>maxValue) value = maxValue;
if (value < 0) value = 0;   // numeric noise can cause values < 0
```

and ij1's own comment on the second clamp is the admission. `maxValue` is `NaN` for a float
image (`:419`), so the *first* clamp is a comparison that is always false there and the
second is the only one that fires — which is how a 32-bit variance can exceed any range at
all while a 16-bit one sticks at 65535.

### The clamp ij1 does not have is unreachable

`writeLineToPixels`' comment is *"No checking for overflow/underflow"* (`:646-647`), and it
is true of the method. Adding a clamp there moves **no cell** of the 459 rows, because none
of the five filter types can leave the input's range — a mean, a median, a minimum and a
maximum of values in `0..maxValue` are in `0..maxValue`, and the variance is clamped by ij1
two lines earlier. The one arm that can exceed the range is the top-hat subtraction, and
that leaves through `ByteProcessor.setPixels` (`:308`), which clamps. Recorded because a
reader looking at the missing clamp should know it was tested and not merely noticed:
`test_the_missing_overflow_clamp_is_unreachable_from_every_row_this_class_backs`.

## 5. The threads control, and what licenses a single-threaded transcription

`doFiltering` runs `Prefs.getThreads()` workers over one shared cache with three atomics
and a `wait()`/`notifyAll()` monitor (`:427-516`). This transcription runs one worker, and
the argument for that is that none of the synchronisation decides a pixel: a line's answer
is read out of the cache, and the cache holds the same values for line y whoever copied
them there.

An argument is not a measurement, so the `threads` group is 36 rows — three filters on
three specimens at 1, 2, 3 and 8 threads — and every count returns the same digest. Two of
the specimens matter for different reasons: `plain8` is 16 rows tall, so all four counts
are real, and `tiny8` is **three** rows tall, so `:324`'s `Math.min(roi.height, numThreads)`
clamps 8 to 3 and the cache stops growing. The machine that measured this reports
`threads.availableProcessors = 24` and `Prefs.getThreads() = 24`, both recorded in the env
table, so the default rows were measured under real contention rather than under an
accidental single thread.

### What the faithful version costs

Measured on this desktop, 8-bit, single-threaded: **~2.2 µs/pixel** for a mean or a maximum
at radius 2, **~4.7 µs/pixel** for a median at radius 2 and **~13 µs/pixel** at radius 5,
linear in the pixel count. That is about five seconds for a 1024×1024 median at radius 2
and fourteen at radius 5 — slow beside ij1's threaded Java, and not slow enough to make a
row unusable. Left un-optimised on purpose: the first vectorisation that would help is
recomputing an area sum instead of carrying one, which is the exact change §4's test
exists to refuse.

## 6. Two intervals of radius are back-compatibility and nothing else

```java
if (radius>=1.5 && radius<1.75) radius = 1.75;
else if (radius>=2.5 && radius<2.85) radius = 2.85;
```

ij1's comment is *"this code creates the same sizes as the previous RankFilters"*. A
transcription without those two lines is right at every other radius and wrong on exactly
those two intervals, which is why the `kernel` group brackets both from below, inside and
above — 1.49, 1.5, 1.74, 1.75 and 2.49, 2.5, 2.84, 2.85 — and why dropping them moves 16
cells.

The rest of the geometry is `r2 = (int)(radius*radius) + 1`, a **truncated** squared radius
plus one, with `+1e-10` inside both square roots so an exact square does not fall to the
integer below. Radius 2 and radius 2.4 are therefore the same kernel (21 points, kRadius 2)
and radius 2.5 is not (29 points, kRadius 3).

## 7. `getMin()` after a filter is reporting the *input*

The reference records `dmin`/`dmax` before `resetMinAndMax()` and `rmin`/`rmax` after, and
the pair is not one reading. `FloatProcessor`'s constructor scans once and caches, so does
`ShortProcessor`'s, and nothing in `rank` invalidates either — a filtered float image's
`getMin()` is still the minimum of the pixels that went in.

PyFiji's `Plane` carries no such cache: `dmin`/`dmax` are `None` until something sets them
and `range()` scans the pixels it has (`image_processor.py:95-116`). The two disagree about
the *input*, not about the filter, so `--compare` diffs `rmin`/`rmax` and records
`dmin`/`dmax` as evidence. It is the same ADR 0007 seam `set_pixels`' docstring describes
from the other side, and the only column in this reference where the two data models are
visibly different objects.

## 8. What the reference cost

Nine specimens, twelve groups, 459 rows, one `jjs` run of a few seconds. No Fiji, no
window, no file opened, `prefs.ijPrefsSize` 0 before and 0 after — which matters more here
than for the blur, because `RankFilters` reads **two** preferences at field-initialisation
time (`Prefs.getThreads()` at `:52` and `Prefs.get("bs.background", true)` at `:35`) and a
JVM that had loaded the team's file would have measured the team's thread count and the
team's background polarity in silence.

`.bs.background` is now a key in `ij1/prefs.py`, and it is the first one there that **two
classes share by name and nothing else**: `BackgroundSubtracter.java:50` reads it and
`:119` writes it back; `RankFilters.java:35` reads the same name and never writes it. So
`Top Hat...` opens with whatever `Subtract Background...` last agreed to and cannot change
it — though not for a click, because `showDialog:138` offers the checkbox at
`lastLightBackground` (`false`, `:41`) and `dialogItemChanged:185` overwrites the field
from that checkbox before `run` reads it. The preference reaches the pixels through the API
door alone.

**One thing the oracle needed that the blur's did not.** `ThreadUtil.start` submits to a
static `ThreadPoolExecutor` whose threads are not daemons and which nothing shuts down, so
the script finishes, writes both tables and then the JVM sits on an idle pool forever — the
first run wrote its files and had to be killed. `System.exit(0)` at the foot of
`rank_filters_reference.js` is what makes `--measure` a command that returns.
