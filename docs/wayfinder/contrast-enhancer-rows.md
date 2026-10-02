# One row whose evidence was a display range, and the class behind it that computes nothing

What [#358](https://github.com/aseeber/PyFiji/issues/358) found building
`ij/plugin/ContrastEnhancer.java`. The reference is
[`contrast-enhancer-reference.tsv`](contrast-enhancer-reference.tsv) — 546 rows measured
from `ij-1.54p.jar` by
[`tools/contrast_enhancer_reference.js`](../../tools/contrast_enhancer_reference.js) with
**no Fiji running and no file opened** — and
[`contrast-enhancer-env.tsv`](contrast-enhancer-env.tsv) records the run's own conditions.
[`tools/contrast_enhancer_survey.py`](../../tools/contrast_enhancer_survey.py) `--compare`
diffs PyFiji against every answerable cell;
[`tests/test_contrast_enhancer.py`](../../tests/test_contrast_enhancer.py) defends the same
claims off the committed file.

| | before | after |
| --- | --- | --- |
| rows this class backs that are answered | 0 of 1 | **1 of 1** — it runs |
| new mechanism names the row cost | — | **0** |
| named absences **retired** in another module | — | **1** (`rank_filters`' `stretch`) |
| `.py` modules under `src/pyfiji` | 130 | **132** — two modules, one row |
| reference rows | — | **546**, in 11 groups over 12 specimens |
| cells agreeing with ij1 | — | **all of them**, with 161 exempt under one named rule (§5) |
| backlog rows | 286 | **285** |
| rows still somebody's to build | 221 | **220** |
| rows PyFiji runs | 136 | **137** |

The row is `Process ▸ Enhance Contrast...` (`IJ_Props.txt:196`, no argument), and it is a
one-row class ticket rather than part of `Process @ specimen-dependent` because
[#142](https://github.com/aseeber/PyFiji/issues/142)'s unit files a class that **measures**
— holds a specimen-dependent row — on its own, so the purpose-built reference ADR 0014:141
asks for is per class.

## 1. Two modules for one row, and the second one had been named five times

`ContrastEnhancer` computes nothing. It calls
`ImageStatistics.getStatistics(ip, MIN_MAX, null)` twice (`:112`, `:119`) and reads seven
fields off the result — `histogram`, `histogram16`, `pixelCount`, `histMin`, `histMax`,
`binSize`, `nBins` — plus `min`/`max` through `ip.getStats()` in `equalize` (`:284`).
Everything the row does with those seven is eleven lines of arithmetic (§3).

`ij.process.ImageStatistics` had been named as an absence by **five** modules, none of
which could build it:

| module | what it said | what the row behind it needed |
| --- | --- | --- |
| `analyzer.py:52-54` | *"which PyFiji has no line of, and which three other tickets name"* | `Analyze ▸ Measure` — and the class is the **second** gate, behind a sparse results table |
| `rank_filters.py:169-171` | *"an `ij.process.ImageStatistics` nothing in `ij1/` builds"* | `Remove Outliers...`' slider **bound**, `getRawStatistics().stdDev` |
| `fft.py:85-95` | `getStatistics(ip, MEAN, null)` | the mean `pad` fills with |
| `byte_processor.py:143` | *"`ip.getStatistics()` is nowhere on this path"* | nothing yet — a reading, not a row |
| `image_converter.py:287-330` | *"Not a transcription of `StackStatistics` and not a stand-in for one"* | a 32-bit conversion's stack extremes |

**Each of those five priced the class from a caller, and all five over-priced it, because
the cost is in the option word rather than in the class.** `MIN_MAX` is one bit.
`ELLIPSE`, `SHAPE_DESCRIPTORS`, `CENTROID`, `CENTER_OF_MASS`, `SKEWNESS`, `KURTOSIS`,
`MEDIAN`, `AREA_FRACTION` and `LIMIT` are a *method per subclass* behind them —
`fitEllipse`, `getCentroid`, `calculateMoments`, `calculateMedian`,
`calculateAreaFraction` — and none is on this path. So `image_statistics.get_statistics`
refuses on the **word**, not on the class:

```
>>> get_statistics(plane, MIN_MAX | ELLIPSE)
NotTranscribed: PyFiji has no ij.process.ImageStatistics' shape and moment options ...
```

which is what lets `Analyze ▸ Measure` pay for them when it arrives and lets this row pay
for none of them. `test_the_statistics_options_refuse_on_the_word_and_not_on_the_class`
asserts both directions.

## 2. Four subclasses, and no two of them agree about a histogram

There is no shared histogram and no shared binning. Reading them as one method with four
pixel types is the way to get every field wrong at once. Measured, on the twelve specimens
with no roi:

| | `nBins` | `binSize` | `histMin`/`histMax` | `histogram16` |
| --- | --- | --- | --- | --- |
| `ByteStatistics` | 256 | **1.0**, the field default — nothing assigns it | **0 and 255**, pinned by `getRawStatistics` (`ImageStatistics.java:140-141`) whatever the pixels are | `null` |
| `ShortStatistics` | 256 | `(histMax-histMin+1)/nBins` | the **data's own** extremes | the raw array — `max+1` long, not 65536 |
| `FloatStatistics` | 256 | `(histMax-histMin)/nBins` — **no `+1`** | the data's own extremes | `null` |
| `ColorStatistics` | 256 | 1.0 | 0 and 255 | `null` |

Three of those cells are worth the measurement rather than the reading:

**`narrow16`'s `histogram16` is 60041 entries and not 65536.** `ShortStatistics.java:36-37`
takes `ShortProcessor.getHistogram2()` whenever the roi is under 250000 pixels, and that
method's array is `maxof(max+1, 256)` — so its *length* is a function of the brightest
pixel in the selection. It cannot change `hmin`/`hmax`, because every bin it drops is empty
by construction; it changes what `hsize` **is**, and `getMinAndMax` reads `hsize-1` as
`maxindex` (`:179`, `:187`). The same image through `StackStatistics` comes back 65536,
because `sum16BitHistograms` calls `getHistogram()` and not `getHistogram2()`. Both are
cells of the reference.

**`f32`'s `binSize` is 3910.1611328125 and would be 3910.1650390625 with the `+1`.** One
term, and it moves every range derived from a float histogram. `binsize` is the only cell
that moves when the term is planted (§4).

**`mode` is 0 on a 16-bit image and `dmode` is 60040.** `ShortStatistics.getStatistics`
declares `int maxCount = 0;` at `:99`, which **shadows the inherited field**, and writes
`dmode = i` inside a loop guarded on that local (`:103-106`). On the `MIN_MAX` path
`getMode()` is never called (`:46-47` needs the `MODE` bit), so `this.maxCount` stays 0,
`mode` stays 0, and `dmode` holds the raw pixel value of the modal bin rather than a bin
index. `narrow16` measures both spellings on one image:

| | `mode` | `dmode` |
| --- | --- | --- |
| `ShortStatistics`, `MIN_MAX` | 0 | **60040** — a pixel value |
| `StackStatistics.get16BitStatistics` | 249 | **60039.87890625** — `histMin+mode*binSize` |

Two spellings of the mode over one image, differing by a whole bin's worth. A
transcription that unified them would be wrong in both places, and
`FloatStatistics.getMode` is a **third** spelling — it adds `binSize/2.0` when the bins
are not one unit wide (`FloatStatistics.java:131-132`), which on a float image is almost
always.

## 3. Four rules in eleven lines, and a specimen apiece

`getMinAndMax` (`:173-206`) is the whole of the row's arithmetic:

```java
if (saturated>0.0)
    threshold = (int)(stats.pixelCount*saturated/200.0);
else
    threshold = 0;
...
do { i++; count += histogram[i]; found = count>threshold; } while (!found && i<maxindex);
```

| rule | line | the specimen that separates it | measured |
| --- | --- | --- | --- |
| `/200.0` — the percentage is split between the **two** ends | `:181` | all twelve | 88 of the 240 `minmax` cells move when the divisor halves |
| `(int)` and not a round | `:181` | `spike8` at 768 px: 0.35% is 1.344 | 29 cells |
| `count>threshold`, strictly | `:191`, `:200` | **`spike8`**, built for it | 8 of that specimen's 20 |
| the `do/while` bound, `i<maxindex` | `:192`, `:201` | `spike8` at `saturated=200` | `hmin=255, hmax=0` |

The fourth is the one a reading misses. `saturated=200` makes the threshold the whole pixel
count, so no cumulative count is ever greater and **both** walks run to their bound —
`hmin` ends at the top index and `hmax` at 0. Measured on `spike8`: `(255, 0)`. That is
`hmax < hmin`, and `if (hmax>hmin)` at `:135` is what makes the row a silent no-op rather
than an inverted range. `flat8` reaches the same guard from the other side, with
`hmin == hmax` on a single-valued image, and its ten `stretch` rows all report the
untouched 0..255.

And the clamp that would have hidden all of this is **not in this method**: `saturated` is
pinned to 0..100 in `showDialog` (`:89-90`), so the public method answers a negative and a
200 — which is reachable from `RankFilters` and from any other caller.

### A 16-bit range is two raw indices and every other type's is a bin edge

```java
double min = stats.histMin+hmin*stats.binSize;
double max = stats.histMin+hmax*stats.binSize;
if (stats.histogram16!=null && ip instanceof ShortProcessor) {
    min = hmin;
    max = hmax;
}
```

`:136-141`. `histogram16` is non-null for exactly one pixel type, so a `ShortProcessor`
throws the binning away and uses the raw histogram's indices — which *are* pixel values.
The `&&` is not redundant: a `StackStatistics` over a 16-bit stack also fills
`histogram16`, so the second term is what keeps the raw arm off a `FloatProcessor` handed a
stack's statistics.

### `setProcessStack` writes a field that is not in its name

```java
public void setProcessStack(boolean processStack) {
    this.processStack = processStack;
    this.normalize = true;
}
```

`:351-354`, where `setNormalize`, `setEqualize`, `setSaturated` and
`setUseStackHistogram` each write exactly the one field they name. So a caller that asks
for a stack gets a **normalisation** it did not ask for — and `normalize` is set
unconditionally, so `setProcessStack(false)` turns it on too. `showDialog` reaches the same
state by a different route, `if (processStack && !equalize) normalize = true` (`:91-92`).
The reference reads the flag back off the instance after the setter (`nflag`) rather than
inferring it, because these two lines are the only place in the class where a name lies.

### `normalize` builds a table for a float image and hands it to an empty method

`:208-226` has no `return` after `normalizeFloat`, so a 32-bit image is mapped into 0..1
and then a 256-entry table is built for it anyway and passed to `applyTable`, whose
`FloatProcessor` override is `public void applyTable(int[] lut) {}` —
`FloatProcessor.java:444`, an empty body. The observable is identical either way, which is
why this is a note and not a divergence; the transcription builds the table, because a
version that returned early would be right about the pixels and wrong about what the method
does.

`applyTable`'s four overrides are the widest asymmetry in the class's dependencies, and
one of them is why `short_processor.apply_table` is new in #358:

| | entries | roi | tail |
| --- | --- | --- | --- |
| `ByteProcessor.java:504-512` | 256 | respected | — |
| `ShortProcessor.java:463-477` | **65536**, and a throw on any other length | respected | **`findMinAndMax()`** |
| `ColorProcessor.java:629-642` | 256, over all three channels | respected | alpha forced to `0xff` |
| `FloatProcessor.java:444` | — | — | — |

## 4. What the experiments cost, and the one that came back zero

Six rules broken on the committed table, and the cell counts are the reading. Re-derive
with `.venv/Scripts/python.exe -m pytest tests/test_contrast_enhancer.py -k "saturation or
truncated or strictly or bin_width or raw_indices or square_root or process_stack"`.

| rule broken | scoped rows | cells moved | whole table |
| --- | --- | --- | --- |
| `/200.0` → `/100.0` | `minmax` | **88** | 200 |
| `(int)` → round | `minmax` | **29** | 66 |
| `count>threshold` → `>=` | `minmax`, `spike8` | **8** | 100 |
| float `binSize` gains the `+1` | `stats`, the three float specimens | **8** | 104 |
| the `histogram16` raw arm is lost | `stretch`, the two 16-bit specimens | **10** | 48 |
| `sqrt(h)` → `h` | `equalize`, three specimens | **8** | 24 |
| **the `h<2` guard is removed** | `equalize`, all twelve | **0** | 0 |

**The last row is the finding.** `getWeightedValue` is
`if (h<2 || classicEqualization) return h; return sqrt(h)` (`:332-336`), and the guard is
*not* a rule: `sqrt(0)` is 0.0 and `sqrt(1)` is 1.0, so the guard and the square root agree
on every value it protects. It is a fast path in ij1 and nothing else. It sits on the hot
path, it looks load-bearing, and it is the kind of line a reader would defend — which is
why the experiment is worth running rather than reasoning about.

`ramp8` is what makes the *other* half of that experiment honest: every bin holds exactly
one pixel, so the `classic` and `weighted` arms come out byte-identical on it, and the
square root has to be separated on a specimen where a bin holds more. `bimodal8` is that
specimen — two bins of 128, so `sqrt(128)` is 11.3137 against 128.

Three of the seven plants re-spell `getMinAndMax` rather than wrapping it, because two of
the rules are *inside* the loop and a wrapper can only reach the argument. So the harness
gets its own control: `test_the_plant_harness_reproduces_the_method_it_replaces` plants all
three rules **intact** and asserts it moves nothing, without which a mistake in the harness
would read as the rule being load-bearing.

## 5. One divergence: the display range ij1 caches and PyFiji derives

**161 of the reference's cells are exempt from the comparison, and they are all the same
thing.**

`ShortProcessor` and `FloatProcessor` scan their pixels once in the constructor and set
`minMaxSet`; `getMin()` then never rescans (`ShortProcessor.java:248-251`).
`setMinAndMax` additionally sets `fixedScale`, and `findMinAndMax` returns early on it
(`:71-72`) — and `ImageStack.getProcessor(n)` calls `setMinAndMax` with the stack's stored
range on every fresh processor it hands out. So by the time `ContrastEnhancer` writes a
pixel the range is frozen: `applyTable`'s trailing `findMinAndMax()` is suppressed, and a
16-bit image normalised into 0..65535 still reports **60000..60040**.

PyFiji's `Plane` carries no such cache. `dmin`/`dmax` are `None` until something sets them
and `range()` scans the pixels it has (`image_processor.py:95-116`), so the same image
reports 0..65535. That is a divergence in the **range model** and not in this class: it is
one pixel type wider than the one
[`rank-filters.md`](rank-filters.md) recorded for `FloatProcessor` alone, and
`rank_filters_survey` answered it by not diffing `dmin`/`dmax` at all.

This survey keeps them and narrows the exemption to a **checkable** condition: it fires
only where ij1's cell equals the range a fresh processor would have cached, which
`contrast_enhancer_survey._input_range` derives from the specimen recipe. A wrong
`hmin`/`hmax` puts something else in the cell and the exemption does not apply — so the 161
cells it covers are exactly the cells where ij1 declined to look at the pixels, and the 385
where it did look are compared exactly.

**`sranges` is recorded and not diffed either, and the reference is what says why.** All 24
`stack` rows report the *same* pair for every slice, so the column carries no per-slice
information at all — the per-slice ranges the `processStack` loop sets are discarded on the
next `getProcessor` call. PyFiji reaches the same answer by a different route and disagrees
about *when*: `image_stack.stack_of` caches deliberately, so a row that computed a stack
histogram built its `Stack` before the stretch and one that did not built it after. Two of
the 24 rows show that, and `dmin`/`dmax` off `imp.processor()` is the same reading without
the artefact.

## 6. The one arm the oracle would not call

`equalize(imp)`'s 32-bit arm, `:253-256`:

```java
if (imp.getBitDepth()==32) {
    IJ.showMessage("Contrast Enhancer", "Equalization of 32-bit images not supported.");
    return;
}
```

`IJ.showMessage` with no macro running is `new MessageDialog(...)` — a raw modal
`java.awt.Dialog` — so a reference that called it would have put a window on this desktop
and taken the `desktop` lock, which
[`tools/fiji_locks.py`](../../tools/fiji_locks.py) `--census` is the authority on and which
the unattended loop refuses. It is transcribed from source and asserted from the *other*
side instead: `test_equalize_refuses_on_a_thirty_two_bit_image_and_on_no_other_type` drives
the refusal, drives the other three pixel types without one, and drives the processor door.

Three things make that arm's treatment a ruling rather than a gap:

* ~~**`ij.py:886-889` had already ruled** that `ij.gui.MessageDialog` *"is a raw modal
  `java.awt.Dialog` and genuinely has no stand-in here"*~~ — **and quoting that ruling at this
  arm was the defect [#509](https://github.com/aseeber/PyFiji/issues/509) found.** The ruling
  is about a class and `:254` calls a method. `IJ.showMessage` has an `ij==null` arm
  (`IJ.java:816-817`), so the arm is transcribed and this bullet costs nothing at all rather
  than *"no new mechanism name"*. The citation had also gone stale — `ij.py:886-889` is four
  lines inside `IJ.beep`'s docstring (`:882-894`), the method above `IJ.wait` — which is why a
  line number in a quotation is worth less than the quotation. **Re-read rather than copied**,
  because the first correction of this bullet named `IJ.wait` and was off by the one method:
  `:886-889` is where `beep` explains that `ImagePlus.lock` beeps, and `wait` starts at `:897`.
* **`IJ.error` is not a substitute.** `error` aborts the macro (`ij.py:855-856`,
  `IJ.java:823-829`) where `showMessage` does not, and this arm's caller carries on to
  `imp.updateAndDraw()`. Reaching for the built neighbour would have changed what the row
  does on one pixel type.
* **It is a raise at the site and not an entry in `MENU_GAPS`.** The row runs on the other
  three pixel types, and pricing the whole row at a dialog it needs on one of four would
  have been a lie about it — `rank_filters.set_display_range` argued that choice in the
  same words for the absence #358 has now retired, and §7 is why the argument outlived it.

`equalize(ImageProcessor)` has **no bit-depth guard at all** (`:300-302`), so a 32-bit
plane handed straight to it is *inert* rather than refused: the 256-entry table is built and
`FloatProcessor.applyTable`'s empty body drops it. That asymmetry is what makes the
site-raise possible, and the test asserts it by comparing the pixels before and after.

## 7. What this ticket unblocked, and the ruling it vindicated

**`rank_filters.set_display_range` was a refusal and is a call.**
`RankFilters.java:843-846`'s whole body is

```java
if ((ip instanceof ByteProcessor) || (ip instanceof ColorProcessor)) return;
new ContrastEnhancer().stretchHistogram(ip, 0.5);
```

so `Variance...` and `Top Hat...` ran end to end on an 8-bit or RGB image and then refused
on the restretch for a 16- or 32-bit one, with the filtered pixels already in place.
`stretch_histogram_ip(plane, 0.5)` is that method now, and the reference's `stretch2` group
is 36 rows of exactly that door — the two-argument overload — over all twelve specimens.

**That overload is where the wrapper `ImagePlus` earns its place.** ij1's `:127-130` is

```java
useStackHistogram = false;
stretchHistogram(new ImagePlus("", ip), saturated);
```

and PyFiji builds the wrapper rather than short-circuiting it, because on one pixel type
the difference is an answer against a refusal: `ip.setMinAndMax` on a `ColorProcessor` is
not a range write at all — it rescales the pixels through a ramp and forces the alpha byte
opaque (`ColorProcessor.java:161-186`) — and PyFiji's transcription of *that* method,
`color_processor.set_min_and_max`, takes an `ImagePlus` because the range it stores lives
there. `image_plus.ImagePlus.from_array` shares the pixel array rather than copying it, so
the rescale reaches the caller's plane exactly as ij1's reaches the caller's processor.

**And the ruling that kept `stretch` out of `MENU_GAPS` is what made the retirement free.**
Had #328 filed it as a gap, `Variance...` and `Top Hat...` would have been
`NeedsMechanism` in the backlog from #328 until #358 — two rows priced at a display range
for thirty tickets — instead of `runs` throughout. The absence was real and the rows were
not blocked by it, and only a raise at the site can say both.

The neighbouring ruling held for the opposite reason. `Remove Outliers...` names
`GenericDialog.addSlider` and **still refuses**, even though its slider's upper bound is
`imp.getRawStatistics().stdDev` and `image_statistics` fills `stdDev` unconditionally. Had
that mechanism been filed as `ij.process.ImageStatistics`, #358 would have retired a name
whose row still cannot run, and the mechanism queue's number would have turned green on a
row that does not. [#290](https://github.com/aseeber/PyFiji/issues/290)'s rule — the name
has to be the node that *decides* the row — is what stopped that, and this is the first
ticket to test it from the retirement side.

## 8. What the reference cost

One `jjs` run, seconds rather than minutes, no lock and no launch. 546 rows over 12
specimens and 11 groups; `prefs.ijPrefsSize` 0 before and 0 after, so the run measured ij1
and not this machine (#89).

Two things it needed that its predecessors did not:

**It measures a second class.** Half the reference is `stats` and `stackstats` rows
recording `ImageStatistics`' own fields, because a wrong `binSize` and a wrong scan both
arrive as one wrong `dmax` and they are different defects with different fixes. Every
figure in §2 is one of those cells.

**Nashorn's `!==` on a Java `int[]` element compares across types.** The first run put the
MD5 of 1024 zero bytes in `hist_md5` for all 546 rows and a `hist_head` of eight *empty*
bins — a digest that agrees with itself everywhere and with no histogram anywhere. The same
run read the same arrays correctly through `histNonzero`'s neighbour, so the array was fine
and the overload resolution was not: `asIntBuffer().put(arr)` wrote nothing where the
identical call in `pixelBytes` wrote the pixels. Both are now `putInt` in a loop and
`h[i] > 0` rather than `h[i] !== 0`, and the lesson is `measuring.md` §1's again from one
level down — **a digest that never changes is not a digest**, and the cell that caught it
was the human-readable one beside it.

## 9. A green `--compare` says nothing about `run`, and `run` had two defects

**Every one of the 546 cells enters through a public method**, because that is what an
oracle under `jjs` can call with no `WindowManager` and no dialog. So `run(String)`
(`:20-41`) — `IJ.getImage()`, `trimProcessor`, `showDialog`, the `Undo` fork, the dispatch,
the post-hoc `setMinAndMax` — is the part of this class the reference is silent about. And
`command_survey` would have filed the row as `runs` on its **registration** alone:
`classify_row` asks `executer.is_built`, which reads `MENU_ROWS` and `BUILT_LABELS` and
never calls anything.

`test_the_row_runs_end_to_end_through_run_and_not_only_through_its_methods` is what closes
that, driven through the **macro arm** — with `IJ.is_macro()` true, `showDialog` reads its
answers out of the options string and shows no widget (`:44`, `:47`), which is one of the
two arms [`the-macro-fork.md`](the-macro-fork.md) is about and the one a test can drive. It
found two defects, and neither was reachable from any other assertion in this ticket:

* **`IJ.URL2` is an `AttributeError`.** `gd.addHelp(IJ.URL2+…)` at `:71` is what a reader of
  the Java writes, and PyFiji keeps that constant as **module state** in `ij.py:75` rather
  than as a field of the `IJ` object (`browser_launcher.py:72` imports it the same way). So
  `show_dialog` raised before it reached `showDialog`, on the row's only route from a click.
* **`WindowManager.add_image` does not make an image current.** `IJ.get_image()` reads
  `current_image`, which `setCurrentWindow` sets (`window_manager.py:86`) and which in ij1
  an `ImageWindow`'s constructor calls. Without it `run` returns at its first statement —
  and every later assertion in the test would have passed **vacuously**, against an image
  nothing had touched. That is the failure mode the test itself has to be written against,
  not only the code it drives.

The reading generalises past this row: **a class ticket whose reference drives public
methods has bought no evidence about the row's entry point**, and the entry point is the
only part of it a user reaches. The macro arm costs one test.

### And the widget arm found a third thing, which is a verdict on the row

The macro arm reads the dialog's answers by label, so it says nothing about the **widget**
path — where `showDialog`'s three conditions each remove a `getNext*` reader as well as a
widget (`:59`, `:61`, `:66`, then `:76-88`) and a mismatch shifts every later read by one
field, silently. Driving that path with a `show_listener` and ij1's own advances at
`Dialog 12` gives the row's real limit:

| image | area roi | checkbox label | dialog |
| --- | --- | --- | --- |
| 8-, 16- or 32-bit | no | — | **178 × 130** (one slice) or 176 (a stack) |
| 24-bit | no | — | **178 × 107** |
| 24-bit | yes | `Update entire image` | **178 × 130** |
| anything else | yes | `Update all when normalizing` | **refuses** |

That last row wants **195 px** where the two columns give **178 px**, and
`generic_dialog.layout` raises §1's own neighbour: `GridBagLayout's column-growth pass`,
[#324](https://github.com/aseeber/PyFiji/issues/324)'s mechanism, **already declared** —
so the row costs no new name. It is the third dialog to reach that pass after
`ij.gui.RoiDefaultsDialog`'s ([#302](https://github.com/aseeber/PyFiji/issues/302)) and
`ij.plugin.filter.Printer`'s ([#308](https://github.com/aseeber/PyFiji/issues/308)), and
the margin is **17 px — `Printer`'s exactly** (124 against 107 there).

It refuses under the crude 7-px measurer as well (228 against 206), so it is not a font
artefact; the zero-width measurer refuses one cell *earlier*, on the `%` units panel beside
`Saturated pixels:`, which is the reading that measurer contributes and the reason it
cannot be used to ask this question: with no first column every two-column span overflows,
so the cell the complaint names stops being evidence about which cell is the problem.

**The row is still `runs`, and honestly.** ADR 0014's reference measured it `OK` on both
specimens (`command-effects.tsv:266`) and the arm it measured carries no area selection. So
this is `rank_filters`' arrangement one more time — a row that runs where a click usually
lands and refuses by an already-named mechanism where it does not — and the refusal is at
the site, in `generic_dialog`, rather than an entry in this module's `MENU_GAPS`.

## 10. What this ticket did not do

* **`Analyze ▸ Measure` is not built and is not closer than one gate.**
  `image_statistics` is the *second* gate behind that row and the first is still there: a
  sparse `ResultsTable` that can hold a heading with no column (`analyzer.py:37-54`). The
  eight measurement options that row also needs are named in `NOT_TRANSCRIBED["options"]`
  as one mechanism, because they arrive together with the table that reads them.
* **`contrast_adjuster.auto_range`'s flagged approximation is still an approximation.**
  Its docstring says *"ShortStatistics' exact binning. ij1 derives histMin/binSize from
  ImageStatistics; the approximation below bins over lo..hi+1 directly. Close, but not
  proven identical — flagged rather than assumed."* The exact binning exists now, and the
  function has **no caller outside its own tests**, so replacing the body would change a
  number nothing reads and re-verdict no row. Whoever builds
  `Image ▸ Adjust ▸ Brightness/Contrast...` gets the exact version for free and should
  retire the flag in the same commit.
* **`src/pyfiji/ij1/__init__.py`'s prose census is now seven class landings stale** — no
  entry for `fft.py`, `rank_filters.py`, `maximum_finder.py`, `window_organizer.py`,
  `printer.py`, `profiler.py`, `edm.py`, and none for this ticket's two either. #351 ruled
  that adding an eighth line would hide the lapse rather than fix it and that it wants its
  own ticket; #358 is the seventh landing in a row to leave it alone, and the count in this
  bullet is the only thing that moved.
