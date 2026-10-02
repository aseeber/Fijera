# The row has three exits, PyFiji answers two of them in full, and the third stops one statement after it has moved the user's image

[#389](https://github.com/aseeber/PyFiji/issues/389). `Image ▸ Stacks ▸ Tools  ▸ Plot XY
Profile`, `ij.plugin.StackPlotter` — 93 lines, one method, four `private int`s and no static
of its own.

`src/pyfiji/ij1/stack_plotter.py` is the transcription and
`src/pyfiji/ij1/image_plus.py`'s new `image_stack_size` is the one method it needed that the
tree had not got. `docs/wayfinder/stack-plotter-reference.tsv` is **671 cells over 46 cases**,
built by `tools/stack_plotter_reference.js` under `jjs` with no Fiji running and diffed by
`tools/stack_plotter_survey.py --compare`; `docs/wayfinder/stack-plotter-env.tsv` is the
eleven env cells that say the run measured ij1 and not this desktop.
`docs/wayfinder/command-effects.tsv:203` is the same row driven by a **running** Fiji on ADR
0014's two specimens, recorded long before this ticket, and §5 joins to it.
`tests/test_stack_plotter.py` is 23 tests.

The row is a **`NeedsMechanism`** row on `ij.gui.ProfilePlot` — ~~the **fifth** label on that
mechanism, over **five** sentences, and the **third** class to name it after `gel_analyzer`
([#290](https://github.com/aseeber/PyFiji/issues/290), three labels) and `profiler`
([#325](https://github.com/aseeber/PyFiji/issues/325), one)~~ — **the second label, over two
sentences, and the second class, since
[#509](https://github.com/aseeber/PyFiji/issues/509)**: `gel_analyzer` contributes none.
Its three were filed on this name by #290 and reach no `ProfilePlot`, because
`GelAnalyzer.java:124-127` returns on the no-first-lane guard above every arm that constructs
one, so they ran the day `IJ.showMessage`'s headless arm was built and left this mechanism
without it being paid. Both figures are read off `executer.COMMANDS` by
`tests/test_stack_plotter.py`, never off this sentence — **which is the only reason the
departure was caught**, since nothing here or in #290's filing would have shown it. It costs
`MECHANISM_NAMES` nothing: no entry added, no sentence borrowed.

---

## 1. Three exits, and two of them are finished

```java
if (imp.getRoi() == null) {                                          // :24
    IJ.error("Stack Plotter", "Line or rectangular selection required");
    return;
}
int dim = imp.getNDimensions();                                      // :29
if (dim < 3) {                                                       // :30
    IJ.error("Stack Plotter","This plugin requires a stack");
    return;
}
```

Both are transcribed whole and both are measured end to end through `run("")` — the
reference's `guard` group, two cases and 24 cells, every one of them compared and agreeing.
That is unusual for a `NeedsMechanism` row: the four earlier `MENU_GAPS` terms in
`tests/test_menus.py` all refuse at or near the door, and this one has two complete answers
above its refusal.

### And both of them stop a macro

`IJ.error(String,String)` sets `abortMacro = title!=null` (`IJ.java:843`) and reaches
`Macro.abort()` at `:852`. Both calls here pass `"Stack Plotter"`, so a macro that asks this
row for a plot of a single plane **stops** — it does not get a message and carry on.

The reference measures it rather than reading it: `guard`/`macro.abort` is `true` on both
arms, off `Macro.abort`, the package-private static at `Macro.java:22` that the oracle reads
by reflection and clears between cases. PyFiji's `macro.aborted()` agrees on both.

This is the kind of fact `tests/test_macros_rows.py`'s pair cannot see. That test counts
modules naming `Recorder` and modules naming `Interpreter`, and `ij1/stack_plotter.py` names
neither — the class has no options fork, no dialog and no recording. The one macro-visible
thing the row does travels through a static in a different file.

### The message and the test do not agree, and nothing here narrows it

`:24` asks `imp.getRoi() == null`. The message says *line or rectangular*. So a point, a
polygon or a freehand selection all pass `:24` and become `ProfilePlot`'s problem two dozen
statements later. Asserted against the source text in
`tests/test_stack_plotter.py::test_the_selection_test_is_not_null_and_not_the_message_it_prints`,
because a narrowing that is missing cannot be measured by its absence.

---

## 2. The refusal is the second statement of the loop and the first one wrote to the image

```java
for (int i=0; i<length; i++) {
    if (dim == 3) imp.setPosition(i+1);                              // :58
    if (dim > 3) {
        if (plotFrames)
            imp.setPosition(channel,slice,i+1);                      // :61
        else
            imp.setPosition(channel,i+1,frame);                      // :63
    }
    pPlot[i] =  new ProfilePlot(imp);                                // :65
```

`:58-63` then `:65`, in that order. ij1 restores the entry position at `:87-88` — **below**
`output.show()`, with no `try` and no `finally` anywhere in the method — so *every* exit
between `:58` and `:87` leaves the image on the last position the loop set. PyFiji's exit is
`:65` on the **first** iteration.

Measured, on four specimens:

| specimen | entry `(c,z,t)` | ij1 leaves | PyFiji leaves |
| --- | --- | --- | --- |
| `st8` (1×17×1) | `1,1,1` | `1,1,1` | `1,1,1` |
| `mid` (1×6×1) | `1,4,1` | `1,4,1` | `1,1,1` |
| `cz` (3×4×1) | `2,3,1` | `2,3,1` | `2,1,1` |
| `deep` (1×9×2) | `1,7,2` | `1,7,2` | `1,7,1` |

The ij1 column is the reference's `run`/`imp.position` cell on all eight `run` specimens; the
PyFiji column is
`tests/test_stack_plotter.py::test_a_pyfiji_click_leaves_the_image_where_the_first_iteration_put_it`.
Two tables, one claim.

`st8` is the row that makes the shape clear rather than the size: its entry position **is**
`i=0`'s position, so a click there moves nothing at all. The divergence is a property of
*where the row stops*, not of the fact that it stops — which is `circular-roi-maker-rows.md`
§2's finding arriving from the other direction. There, PyFiji's refusal left exactly what a
completed ij1 row left; here it leaves what a *half-finished* one would.

### Nothing PyFiji could do about it would be a transcription

The loop has no unwind to transcribe. A port that saved the position and restored it in a
`finally` would be building a method ij1 has not got, and would then disagree with ij1 on
every arm where ij1 itself fails between `:58` and `:87` — which `ProfilePlot`'s own
`IJ.error` arms can do.

---

## 3. `plot_extent` is a seam, and it is what makes the dispatch gradable

`run:29-50` computes three locals — `dim`, `length`, `plotFrames` — and Java gives a local no
name anything outside the method can read. Four of this reference's ten specimens differ from
each other *in those three values and nowhere else*, so a reference that could not reach them
would be grading this row's dispatch nowhere at all.

The five statements therefore moved bodily out of `run` into `StackPlotter.plot_extent`, with
their citations, and `run` reads all three from one place.
[#367](https://github.com/aseeber/PyFiji/issues/367)'s rule for exactly this move — *a
structural change to a transcription must keep ij1's names* — is met: the four `private int`s
are `channel`, `slice`, `frame` and `frames` as ij1 spells them, `run` is still `run`, and
`plot_extent` is a name ij1 has no method for, so `tools/claim_audit.py` reads it as the
addition it is and `tools/port_barrier.py --method StackPlotter.run` still answers
**refuses**.

The oracle's `extent` group is the same five statements **restated** in JavaScript — the one
group in this reference whose Java is retyped rather than driven. What checks the restatement
is the `run` group beside it: `out.stackSize` is `length`, and which axis the plots walk is
`plotFrames`' only consequence.

---

## 4. `dim==4 && length==1` is the only way `plotFrames` goes false

```java
length = frames = imp.getNFrames();                                  // :44
if (dim==4 && length==1) {                                           // :45
    plotFrames = false;                                              // :46
    length = imp.getNSlices();                                       // :47
}
```

A four-dimensional image with **one frame** — channels and slices and nothing else — is
replotted over its **slices**. Every other `dim>3` image is plotted over its frames whether it
has more than one or not, and `dim==5` never reaches the test at all.

| specimen | `nC×nZ×nT` | `dim` | `plotFrames` | `length` | from |
| --- | --- | --- | --- | --- | --- |
| `zt` | 1×3×4 | 4 | `true` | 4 | `getNFrames` |
| `cz` | 3×4×1 | 4 | `false` | 4 | `getNSlices` |
| `czt` | 2×3×4 | 5 | `true` | 4 | `getNFrames` |
| `deep` | 1×9×2 | 4 | `true` | 2 | `getNFrames` |

So `cz` (3×4×1) and `czt` (2×3×4) take different arms for a reason that has nothing to do with
how many frames `czt` has. Read off the reference's `extent` group, all ten specimens, and
re-derived from PyFiji's own `plot_extent` in
`test_plot_extent_answers_what_ij1_answers_on_every_specimen`.

### `:44` is a chained assignment and both halves matter

`frames` is written for the `:45` test and never read again; `length` is the loop bound. A
transcription that dropped `frames` would be right about every observable this row produces
and wrong about the object it leaves behind — which the `guard` and `run` groups both read,
and which `cz` is the one specimen to separate: `:47` reassigns `length` to 4 and leaves
`frames` at 1.

---

## 5. The output is positioned with an index from a different axis

```java
ImagePlus output = new ImagePlus("Profile Plots",stack);             // :84
output.show();                                                       // :85
output.setSlice(slice);                                              // :86
```

On the `dim>3` arm `slice` is `imp.getSlice()` — a **z** index — and `output`'s stack is one
plot per **frame**. The two axes are not the same axis and nothing between `:44` and `:86`
converts one to the other.

| specimen | `nZ×nT` | `slice` handed to `:86` | output slices | output opens on |
| --- | --- | --- | --- | --- |
| `zt` | 3×4 | 2 | 4 | 2 |
| `czt` | 3×4 | 2 | 4 | 2 |
| `deep` | 9×2 | 7 | 2 | **1** |

`deep` is where it shows: `setSlice(7)` is refused whole by `ImagePlus.java:1971`'s range
guard — no store, no repaint — and the output opens on 1. `zt` and `czt` are in range by
arithmetic accident and open on a plot that has nothing to do with the slice they name.

Recorded rather than fixed: `:86` is twenty-one statements below the refusal. The cells are
the reference's `run` group and are gated in `--compare`.

### The plot itself is 696×405 and a running Fiji says the same

`docs/wayfinder/command-effects.tsv:203` recorded `img.w=696; img.h=405` for this row on both
of ADR 0014's specimens — a 64×64×17 8-bit stack and a 96×64×16 16-bit one, each with a 16×16
rectangle at 32,32. This reference's `st8` and `st16` are those two specimens, and its `run`
group answers `out.w=696, out.h=405` on **every** one of its eight. So the plot a `PlotWindow`
wraps and the plot the batch image table holds are the same image, which is what
`Interpreter.setBatchMode(true)` buys.

---

## 6. The y-axis of every plot this row draws contains zero

```java
double ymin = 0;                                                     // :55
double ymax = 0;                                                     // :56
...
if (pPlot[i].getMin() < ymin) ymin = pPlot[i].getMin();              // :67
if (pPlot[i].getMax() > ymax) ymax = pPlot[i].getMax();              // :68
```

The accumulators are seeded at `0` and moved only by `<` and `>`, so `:67` can lower `ymin`
and can do nothing else. A stack whose profiles never come near zero gets a y-axis that starts
there anyway.

| specimen | data range | `ymin` | `ymax` |
| --- | --- | --- | --- |
| `st8` | 97.5 – 152.5 | **0.0** | 152.5 |
| `st16` | 60766.5 – 61306.5 | **0.0** | 61306.5 |
| `high` | 133.5 – 151.5 | **0.0** | 151.5 |
| `deep` | 104.875 – 138.0625 | **0.0** | 138.0625 |

`ymin` is `0.0` on all eight measured specimens and `dataMin` is above zero on all eight;
`ymax` equals `dataMax` on all eight, because `:68` seeded at zero can only be right for
non-negative data. `st16` is the extreme and it is the most ordinary of the four: a 16-bit
stack of real data occupies 60766.5 to 61306.5, and the plot draws it as the top **0.9%** of
an axis running from zero.

The `high` specimen exists for nothing but this — five planes filled `120 + ((x+y+n) % 40)`,
so no column average can come within a hundred of zero. It is the only specimen here whose
pixel recipe was chosen for the y-axis rather than for the dispatch.

Gated in `--compare`: these are `ProfilePlot`'s numbers, read through `getMin()`/`getMax()`.
Recorded because they are what the mechanism will be graded against, and because a reading
this stark is worth having before somebody decides `ymin = 0` was a typo.

---

## 7. Two stack sizes, one field, and the difference is unreachable from this row

`:37` calls `getImageStackSize()`. `:50` calls `getCurrentSlice()`, which goes through
`getStackSize()`. ij1 keeps both methods and they differ by exactly two things:

```java
if (stack==null || oneSliceStack) return 1;     // getStackSize,      ImagePlus.java:1239
if (stack==null)                  return 1;     // getImageStackSize, ImagePlus.java:1250
...
if (slices<=0) slices = 1;                      // getStackSize,      :1243
if (slices==0) slices = 1;                      // getImageStackSize, :1254
```

The second difference can only bite for a negative size no `ImageStack` produces, so the whole
of it is `oneSliceStack`. PyFiji has no such field — ADR 0007 leaves the count to the shape,
and a cached stack is a view of it — so `image_plus.image_stack_size` and
`image_plus.stack_size` have identical bodies.

That is a divergence and not a duplication, and the reference is what makes the difference a
*measurement* rather than a reading: `dims`/`oneSliceStack` is `false` on all ten specimens,
and the one image where ij1's two methods disagree needs a cached one-slice stack — which
answers **2** to `getNDimensions()` and leaves this row at `:32` before `:37` is ever read.

`image_stack_size` is declared as its own method anyway, because `:37` calls that one and not
the other, and a transcription that silently redirected the call would make the reading
unrecoverable.

---

## 8. What the reference could not drive, and what stands in for it

Three boundaries, and they are boundaries rather than omissions.

**The window.** `output.show()` under batch mode builds no `PlotWindow`, so the
`1576,153,722,487` geometry `command-effects.tsv:203` recorded is a running Fiji's and stays
that row's. Re-taking it needs the `desktop` lock. What is here is the image inside it, and §5
is the join that says the image is the same one.

**`ProfilePlot`'s line arm.** `:24` admits any selection and `ProfilePlot` narrows it; every
specimen here carries a rectangle, so the line-profile path is measured nowhere. It is the
mechanism's own path and the mechanism's ticket is where it belongs —
`profile_plot.py`'s header has been saying since #290 that `ProfilePlot.<init>` and
`getProfile` are `mechanism_reach.SITES`' two nodes for this name.

**`:66`'s `if (pPlot[i] == null) return;`.** Dead on every path — `new` cannot return null in
Java — so it is **named** in `ij1/stack_plotter.py`'s *NOT TRANSCRIBED* section rather than
reproduced, because Python has no expression that reproduces a branch nothing can take.
`test_the_dead_null_test_at_66_is_named_rather_than_transcribed` asserts the naming against
the line it names, so the two cannot drift.

---

## 9. What `--compare` costs and what it grades

```
.venv/Scripts/python.exe tools/stack_plotter_survey.py --measure
.venv/Scripts/python.exe tools/stack_plotter_survey.py --compare
```

**671 cells over 46 cases: 321 compared, 321 agree, 0 disagree, 350 gated.**

| group | cells | gated | what it is |
| --- | --- | --- | --- |
| `statics` | 6 | – | the four `private int`s and `ProfilePlot`'s pair, fresh |
| `dims` | 120 | – | every `ImagePlus` answer the dispatch reads, ten specimens |
| `extent` | 80 | – | `run:24-50`, restated and graded |
| `guard` | 24 | – | the two `IJ.error` exits, driven through `run("")` |
| `walk` | 91 | – | every `setPosition` the loop makes, index by index |
| `ylimits` | 156 | **156** | the accumulator and each frame's profile |
| `run` | 194 | **194** | the whole row under batch mode, output pixels included |

`GATED` is keyed by **group** and holds two entries, not a per-field table like
`grid_survey`'s. That is the shape the refusal has: `:65` is one statement, everything above it
is reachable and everything below it is not, and the two groups below it are below it
*entirely*. Twelve copies of one sentence would say less.

**No `--check`**, which is `circular_roi_maker_survey`'s and `grid_survey`'s shape: `--measure`
and `--compare` are the two doors and `tests/test_stack_plotter.py` is the ratchet.
`CLAUDE.md`'s running total therefore needs no correction — this landing adds no tool to
`check_sweep`'s population.

`tools/fiji_locks.py` files the oracle in the **neither** bucket, a thirty-sixth consecutive —
and the first in that bucket that shows an image on purpose. `docs/wayfinder/fiji-locks.md` §3
has the four post-conditions that keep it there.

### What is still owed

`Image ▸ Stacks ▸ Tools ` now holds three answered rows — `Insert...`, `Montage to Stack...`
and this one — and `docs/wayfinder/stacks-tools-rows.md` is the submenu's own account.
~~*`Insert...` (`NeedsMechanism`, a modal message box)*~~ **runs since
[#509](https://github.com/aseeber/PyFiji/issues/509)**, which built `IJ.showMessage`'s
headless arm: every arm of `StackInserter.run` that does not insert ends in a notice, and a
notice is one line on stdout.

What turns this row green is `ij.gui.ProfilePlot`, and paying it reaches **one** other label:
`Analyze ▸ Plot Profile`. ~~*and `Analyze ▸ Gels`' `Plot Lanes`, `Re-plot Lanes` and `Label
Peaks` … `Label Peaks`' own sentence says it wants the mechanism and then a mouse*~~ — #509
found that none of the three was ever behind this class. `GelAnalyzer.java:124-127` returns on
the no-first-lane guard above every arm that constructs a `ProfilePlot`, so all three end in
the same notice `Insert...` does and the plotter arms sit below a `return` no row of the 422
gets past. They were filed here by #290 and they left without this mechanism being paid, which
is the only way a queue entry has ever shrunk from underneath. `tests/test_stack_plotter.py`
derives the pair that is left rather than naming it, and is where this paragraph's count
should be read off.

Nothing of `ij.plugin.StackPlotter` itself is owed — every statement above `:54` is
transcribed, and the reference has the rest waiting.
