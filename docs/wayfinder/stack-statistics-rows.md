# `ij.plugin.Stack_Statistics`, one row, and a measurement bit that decides nothing alone

[#392](https://github.com/aseeber/PyFiji/issues/392) — forty lines of ij1 over a class this
port already owned, and **the first row here whose whole cost was narrowing a refusal rather
than writing a transcription.**

| row | tier | arg | measured arm(s) | answer |
| --- | --- | --- | --- | --- |
| `Image ▸ Stacks ▸ Statistics` | specimen-dependent | `(none)` | 8-bit, 16-bit, RGB and 32-bit stacks; four selection shapes; both states of the `LIMIT` bit; calibrated and not | **runs** |

The module is [`src/pyfiji/ij1/stack_statistics.py`](../../src/pyfiji/ij1/stack_statistics.py)
and the tests are [`tests/test_stack_statistics.py`](../../tests/test_stack_statistics.py).
The reference is `stack-statistics-reference.tsv`, taken under `jjs` with no Fiji running by
[`tools/stack_statistics_reference.js`](../../tools/stack_statistics_reference.js); read its
row count and case count off `stack-statistics-env.tsv`'s `rows` and `rows.ok`, which the
oracle writes. `.venv/Scripts/python.exe tools/stack_statistics_survey.py --compare` is the
differ and it reports **all agreeing**.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket; `fiji-locks.md` §3 has the entry, including why driving a plugin's whole
`run` still owes no session.

Every line number below is `build/ij1src/ImageJ-1.54p/ij/plugin/Stack_Statistics.java` unless
it says otherwise.

---

## 1. The class this row is made of was already here, and the row still did not run

`ij.process.StackStatistics` is 360 lines: two histogram summers, a two-pass float scan, a
`long[]` accumulator narrowed to an `int[]`, and four separate spellings of the mode.
[#358](https://github.com/aseeber/PyFiji/issues/358) transcribed all of it — for
`ij.plugin.ContrastEnhancer`'s *Use stack histogram* checkbox, a different row in a different
menu — and graded it against twelve specimens. So a reader pricing this ticket off *the
mechanism is already here* would have priced it at the forty lines of `run`.

They would have been right about the transcription and wrong about the row, because the row
did not run. `:15` is

    Analyzer.setMeasurements(measurements | Measurements.LIMIT);

and `image_statistics._limit_to_threshold` refused on that bit. Building `run` faithfully
would have produced a command that raised `NotTranscribed` on every image it was pointed at.

## 2. ij1 spends the bit on a conjunction, and this row is the only caller that sets it

All three methods behind `new StackStatistics(imp)` read the bit into a local
(`StackStatistics.java:32`, `:164`, `:246`) and then spend it on a second term:

    if (limitToThreshold && ip.isThreshold())                                  :36, :168
    if (limitToThreshold && ip.getMinThreshold()!=ImageProcessor.NO_THRESHOLD)       :250

and `ImageProcessor.java:804-806` is `getMinThreshold()!=NO_THRESHOLD`, so those are one test
written twice. **The bit alone changes nothing.**

That is measured rather than read off three `if`s. The reference's `limit` group drives all
four corners of the conjunction on seven specimens, and on `g8` — the 64×64×17 8-bit stack —
the three corners without both halves come back identical:

| the bit | a threshold | `longPixelCount` | `min` | `max` | `mean` |
| --- | --- | --: | --: | --: | --: |
| clear | no | 69632 | 0.0 | 255.0 | 58.546501608455884 |
| **set** | no | 69632 | 0.0 | 255.0 | 58.546501608455884 |
| clear | **yes** | 69632 | 0.0 | 255.0 | 58.546501608455884 |
| **set** | **yes** | 19839 | 51.0 | 199.0 | 96.4116134885831 |

`test_the_limit_group_can_tell_the_conjunction_from_the_bit` asserts that shape rather than
those cells — three corners equal, the fourth not — on every specimen that can hold a
threshold, because a `limit` group whose four corners all agreed would pass every cell
comparison in this file while grading nothing.

And `rgb` is the control that says so from the other direction: `ImageProcessor.setThreshold`
returns at `:511-512` for a `ColorProcessor`, so an RGB stack cannot be thresholded at all and
**all four** of its corners agree. A specimen where the bit provably cannot matter is what
turns the table above from a coincidence into a comparison.

The reason nobody found this earlier is that the bit had no caller. A grep over the pinned
tree for a statement that writes the system measurement word with `LIMIT` in it returns
exactly one line, and it is `:15` —
`test_the_row_is_the_only_ij1_statement_that_widens_the_word_unasked` is that grep, run rather
than quoted. `ij.macro.Functions:4739` reaches the bit only because a script asked
(`setOption("limit", …)`), and `ij.IJ:709` builds an option word per call and stores nothing.
So while this row was unbuilt, refusing on the bit refused nothing anybody could reach.

## 3. The threshold is not an edge of this row. It is what the row is for

`docs/wayfinder/command-effects.tsv:192` is the cell this row is graded against — a click in a
running Fiji, recorded on two specimens — and **both of them carry a threshold**: `thr=51-199`
on the 8-bit stack and `thr=61259-62009` on the 16-bit one. Those two bands are the
reference's own, and `g8` and `g16` are built to the recorded dimensions (64×64×17 and a
96-wide, 64-tall, 16-slice 16-bit stack) for the same reason.

So a transcription that had implemented only the unthresholded arm would have run, written a
Results row, and been wrong in the one place anybody had looked. The band is the normal case
here because the plugin turns the bit on itself: *Statistics* over a thresholded stack is what
the command is asked to do.

Both specimens carry pixels at exactly the band's endpoints — 51 and 199, 61259 and 62009 — so
the inclusivity of `v>=minThreshold` and `v<=maxThreshold` is graded rather than assumed.

## 4. `%Volume` has three denominators and one of them measures the stack twice

`:44` is `stats.longPixelCount*100.0/stackVoxels`, and `stackVoxels` is chosen by the
selection at `:27-37`:

| selection | denominator | cost |
| --- | --- | --- |
| none | `width * height * stackSize` | `:28`, three reads |
| a rectangle | `r.width * r.height * stackSize` | `:30-31`, a `getBounds` |
| any other area | **a second `StackStatistics`**, with the `LIMIT` bit explicitly cleared | `:33-36`, a whole second pass |

The second pass exists for one number. The numerator keeps the threshold and the denominator
drops it, which is what makes the percentage mean *how much of the selection is inside the
band* rather than *how much of the image is selected*. Deleting that distinction — always
dividing by the whole stack — moves 36 cells of the reference.

**A non-area selection is measured and only then deleted.** `:16` constructs the statistics;
`:20-24` is the roi check. So a line selection narrows the numerator to its bounding box and
is then discarded, leaving the denominator the whole image — `ImageProcessor.java:909-910`
hands the processor `roi.getBounds()` and `roi.getMask()`, and an open line's mask is null.
Writing those two statements in the order a reader would guess moves 70 cells.

## 5. A line's bounding box is one pixel wider than its coordinates span

`Line(1, 1, 6, 6)` spans five pixels in each axis and its bounds are **6×6**.
`Roi.setIntBounds` (`Roi.java:531-543`) takes a different arm for open lines and points:

    width = (int)Math.floor(bounds.x + bounds.width + 1.5) - x;

so the integer box encloses both endpoints rather than the segment between them. The `stats`
group's line rows count 36 pixels a slice for that reason and not for the obvious one.

This is why the reference has a `roi` group at all. A selection is an **input** to every other
group here, and the two sides build it from different recipes — ij1 from two endpoints, PyFiji
from a box — so the group records ij1's `getBounds()`, `getType()`, `isArea()` and the count
of non-zero bytes in `getMask()`, and the survey grades PyFiji's own against them. An input
nobody measured is a guess, and a guess that happens to be right is the worst kind.

The same group grades `oval_mask.get_mask` against `OvalRoi.getMask()` as a side effect: an
`OvalRoi(2,1,4,5)` masks **16** of its 20 box pixels, and a 16×16 one masks 208 of 256.

## 6. The mask was the second thing the row needed and the port did not have

ij1's two histogram summers call `ip.setRoi(roi)` inside the slice loop (`:179`, `:262`) and
`doCalculations` takes `ip.getMaskArray()` once from slice 1 (`:45-46`). All three therefore
count inside the *shape*. PyFiji's transcription passed only the bounding rectangle, so an
oval selection would have counted its box: 340 pixels where ij1 counts 272. That arm was
unreachable before this row, because `ContrastEnhancer` — the only caller `StackStatistics`
had — never puts a shaped selection on it.

`image_statistics._roi_mask` is now `plugin_filter_runner.mask_of`, which is ij1's
`ImagePlus.getMask()` with the rectangle's `None` and the oval's array built and the polygon
family refusing by name. One spelling of a mask in this port rather than two. Deleting it
moves 167 cells.

## 7. Three small facts with an ij1 line each

* **The column is `dmode` and not `mode`** (`:49`), so it is a pixel value and not a bin
  index. The two disagree by a whole bin's width on a 16-bit stack, where
  `StackStatistics.getMode` (`:328-345`) returns `histMin+mode*binSize`. Swapping them moves
  26 cells.
* **The calibrated column's heading carries the unit** (`:42-43`), and the `if` has no braces
  — the guarded `addValue` is not even indented under it in ij1's source. `getUnits()` is the
  plural form (`Calibration.java:173-175`), so a `micron` calibration reads
  `Volume(microns^3)`. The column appears only when `pixelWidth*pixelHeight*pixelDepth` is not
  1.0.
* **The measurement word is put back** (`:17`), so a row that measured with the bit on leaves
  it off. Every `row` and `calib` case in the reference ends at 19, which is what makes this
  command safe to click twice — and what makes the `limit` group's *bit clear* corners
  meaningful, since they run after a `row` case has had it set.

## 8. What each decision is worth, run rather than asserted

`MUTANTS_WORTH` in `tests/test_stack_statistics.py` owns these figures and the test beside it
is their derivation: each decision is deleted in turn and the whole reference re-diffed.

| decision deleted | cells that move |
| --- | --: |
| the guard is the `LIMIT` bit alone | 1205 |
| the guard is the threshold alone, ignoring the bit | 80 |
| no mask, the bounding box only | 167 |
| the `Mode` column takes `stats.mode` | 26 |
| the non-area selection is deleted before it is measured | 70 |
| `%Volume`'s denominator is always the whole stack | 36 |

Six decisions, six different sizes, no two of them the same — so no single cell is carrying
the comparison and no decision rides on another's evidence. The first line is the one worth
reading twice: it is not a different answer, it is a **refusal**, and 1205 of 2570 cells is
what refusing on the bit costs once the row exists.

## 9. What moved in the ledgers

* `destination_check.py 392` exits 0; backlog **201 → 200**.
* `BACKLOG_GROUPS` **unmoved at 53**, and its own note predicted otherwise: a group is a
  `(submenu, tier)` key, and `Image > Stacks @ specimen-dependent` still holds `Reslice [/]...`
  and its neighbours.
* `TICKETS` **73 → 72**, `TICKETS_BY_CLASS` **52 → 51**, `TICKETS_BY_SUBMENU` unmoved at 21 for
  a third landing running.
* `TICKETS - len(span_only)` **26 → 25 — the first time that gap has moved in eleven
  landings.** Every earlier one-row class was the last row of its submenu key, so both rules
  lost a ticket together; this one is the last row of its class and not of its key, so the
  rival rule lost nothing. The widest key's reference count falls **8 → 7** for the same
  reason, and `span_only` holds at 47.
* `port_barrier` **211 → 212 modules**, with `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS`
  **unmoved** — the new module authors no refusal, and the three `_refuse("limit")` sites this
  ticket removed were *calls* to a def that is still there. A ticket can retire a refusal from
  three methods without moving a count of where refusals are written.
* `join_keys` **103 → 104 sites, 40 → 41 files, 78 → 79 groups**, and `accumulators` **6 → 7**
  — the second of eleven `read_env` landings to move both halves of that pin.
* `fiji-locks` *neither* **38 → 39**.
* `test_macros_rows`' denominator **211 → 212** with both numerators unmoved, the first landing
  in that chain to widen the population and name neither the recorder nor the interpreter.

What this leaves behind: `ij.process.StackStatistics` is now reachable with a threshold and a
mask, which is the state `ij.plugin.Histogram` and `ij.plugin.ZAxisProfiler` will both find it
in — `ij.gui.HistogramPlot:53` and `HistogramWindow:119` read the same `LIMIT` bit, and
`ZAxisProfiler:180` reads it as a whole-word comparison. The plane door is untouched:
`get_statistics` still refuses the bit by name, because its subject is a `Plane` and a `Plane`
carries no threshold.
