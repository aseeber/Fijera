# MaximumFinder's watershed half, and the two classes it drags in

Findings from [#107](https://github.com/aseeber/PyFiji/issues/107) — `Process ▸ Find
Maxima...`'s **`Segmented Particles`** output type, the half
[#85](https://github.com/aseeber/PyFiji/issues/85) measured and deliberately did not build.
What was built: the ten watershed methods in `src/pyfiji/ij1/maximum_finder.py`, plus
`src/pyfiji/ij1/wand.py` and `src/pyfiji/ij1/polygon_filler.py`.

**The reference did not move.** `docs/wayfinder/find-maxima-reference.tsv` already carried all
320 `SEGMENTED` rows, measured by the same five-second `jjs` sweep #85 built.
`tools/find_maxima_survey.py --compare` went from

    1472 reference rows: 1144 agree, 0 disagree, 328 not answerable
         320  REFUSED: MaximumFinder's watershed half is not built

to

    1472 reference rows: 1464 agree, 0 disagree, 8 not answerable
           8  NOT RUN: no OvalRoi: Roi.contains is the box

with **no new specimen, no new instrument and no launch** — which is the whole reason this
was a separate ticket rather than a bigger #85.

## What the ticket did not predict, and it is the interesting part

The ticket listed ten methods and named `ij.gui.Wand` as an eleventh transcription. It was
right about both. What it missed is that **`Wand` alone is not enough** — `deleteParticle`
(`:1101-1114`) does this:

```java
wand.autoOutline(x, y, 255, 255);
Roi roi = new PolygonRoi(wand.xpoints, wand.ypoints, wand.npoints, Roi.TRACED_ROI);
ip.snapshot();  ip.setRoi(roi);  ip.fill();  ip.reset(ip.getMask());
```

`ip.getMask()` on a `PolygonRoi` is `ij/process/PolygonFiller.java` — a **scan-line
rasteriser**, and PyFiji had none. So the eleventh transcription was two: the tracer and the
filler. That is 160 of the 320 rows, the ones with `excludeOnEdges` set, and they are not
cosmetic: on `peaks8` the exclusion takes the mask from 3680 nonzero pixels to 993.

### It is *not* the rasteriser #96 is waiting for

The tempting next move was to point `plugin_filter_runner.mask_of` — which refused every
non-rectangular selection — at the new filler.
[#96](https://github.com/aseeber/PyFiji/issues/96) would then have looked settled. It is not:

- **`OvalRoi.getMask` is a different algorithm.** `OvalRoi.java:403-425` walks the ellipse
  analytically; a polygon approximation of an oval disagrees with it pixel for pixel.
- **`Roi.getMask()` on the base rectangle returns null**, which `mask_of` already answers.
- What #107 settled is **one subclass' mask**, for integer vertices only. `PolygonFiller`'s
  float arm (`:121-150`) — sub-pixel coordinates, splines, and NaN-separated multi-polygons —
  is a named absence.

`test_the_oval_mask_is_analytic_and_the_polygon_mask_is_still_a_different_thing` asserts both
halves of that, and it is what stops a later reader collapsing the two. #96 **split** the
rasteriser question rather than answering it whole, and
[#121](https://github.com/aseeber/PyFiji/issues/121) has since built the oval half as
[`oval_mask.py`](../../src/pyfiji/ij1/oval_mask.py) — a per-pixel predicate, not a second
rasteriser, whose whole risk is the centre. So the test's assertion flipped from *"the runner
still refuses"* to *"the runner answers, and answers with the analytic mask rather than with
`PolygonFiller`"*, which is the same claim with the gap closed. The float-arm polygon half named
above still has no ticket.

> Two citation corrections came out of building it, both from reading 1.54p rather than the
> 1.54u the older modules cite. `OvalRoi.java:290-310` above is `draw`'s handles and
> `drawPixels`; `getMask` is `:403-425`. And `OvalRoi.getMask` is not what
> `ImageProcessor.fillOval` paints *directly* — `fillOval` (`:1338-1343`) goes through
> `getPolygon()`, which is this mask traced by `Wand.autoOutline` and refilled by
> `PolygonFiller`. The two agree box for box, measured; the identity is a fixed point rather
> than a definition.

## Four things in the arithmetic worth writing down

### `flat8` divides by zero, and ij1 gets `Infinity`

`make8bit:846` is `factor = 253/(globalMax-minValue)`. On a uniform image that denominator is
**0**, and Java's double division answers `Infinity` rather than throwing. Then
`(rawValue-offset)*factor` is `0.0 * Infinity` = NaN, and `Math.round(NaN)` is **0** — because
the JDK specifies `Math.round(double)` as a `(long)` cast of `floor(d+0.5)`, and a narrowing
cast sends NaN to zero. So ij1's rescale answers `1`, not a garbage byte.

Python raises on `253/0.0`, so this is the one place the arithmetic is only a transcription if
it is written through numpy under `np.errstate`. It was the first thing `--compare` found.

Moot for the *answer* on that specimen — `flat8` has no maxima, so `analyzeAndMarkMaxima`'s
`nMax==0` branch marks every pixel `MAX_AREA` and every pixel becomes 255 anyway. But it is
the branch that runs, and a transcription that raised there would have failed 16 rows for a
reason unrelated to the watershed.

### `Math.round` is not `np.rint`

`Math.round(double)` is `floor(x + 0.5)`, so ties go **up**. `np.rint` sends them to the
nearest *even*. On a 253-level rescale ties are common, and `near16`'s plateau sits on one. A
mutant of exactly this survived nothing — it is killed by the reference — but it is the sort
of substitution that reads as a tidy-up.

### `lastLen`, not `listLen`, bounds `cleanupMaxima`'s flattening

`cleanupMaxima` floods down level by level until it touches a real maximum, then flattens
"all the points higher than the level of the saddle point" (`:964`). The bound is `lastLen` —
the list length as it stood **before** the level that found the saddle — so the pixels added
at the saddle level itself are left alone. Using `listLen` would flatten the saddle too and
merge the two particles it separates. One identifier, and it is the difference between a
segmentation and a blur.

### `watershedSegment` takes a shortcut and `cleanupExtraLines` is the correction

ij1's own comment at `:1206-1210` says the principled thing — promote *every* unprocessed
pixel to the next level — "would make it very slow for some images", so it promotes only the
pixels on the image border or touching a below-threshold area. What that leaves stranded at
local minima is cleaned up afterwards by `cleanupExtraLines`, which is why `:540` skips that
call **only for an EDM**: a distance map has no local minima to strand anything at.

So the two methods are one mechanism, and the `if (!isEDM)` is load-bearing rather than an
optimisation. Both mutants of it are killed.

## The wand's answer is not what a reader expects, so it was measured

Two claims about `Wand` had no reference cell of their own, and both of my first guesses were
wrong. `Wand` + `PolygonRoi(TRACED_ROI).getMask()` run directly under `jjs` — the same
technique, four shapes, one second — settled them:

| shape | ij1's vertices | ij1's mask |
| --- | --- | --- |
| one pixel at (1,1) | `x=[2,1,1,2] y=[2,2,1,1]` | `#` |
| two pixels touching at a corner | `x=[2,3,3,2,2,1,1,2]` | `#.` / `.#` |
| an L of five pixels | `x=[3,1,1,0,0,3]` | `###` / `#..` / `#..` |
| a 3x2 block | `x=[3,0,0,3] y=[2,2,0,0]` | `###` / `###` |

**The diagonal case is the surprise.** The trace *is* 8-connected — it reaches the far pixel,
so the outline encloses both — and the filled mask is still only the two pixels. The path
passes through the shared vertex **twice** (`2` appears at index 0 and index 4), and `Wand`'s
own header (`:11-13`) says exactly that case leaves "holes at the boundary". A transcription
that reasoned "8-connected, so the 2x2 fills" would have been wrong in the direction that
looks right.

And the trace **starts to the right of the seed, walking down**, not at the seed: `autoOutline`
walks x rightward until it leaves the region, so `traceEdge` gets a vertex whose left pixel is
inside and takes its `startDirection = 3` arm.

### One flag word decides everything about that trace, and it is a *threshold* argument

`deleteParticle` calls `wand.autoOutline(x, y, 255, 255)` — the `int` overload at `:94`. That
one line fixes every mode flag:

- `thresholdMode` true, so the thresholds are the arguments;
- `legacyMode` true, because it is `mode & LEGACY_MODE && tolerance == 0`;
- therefore `fourConnected = !thresholdMode && !isLine(x, y)` is **false**, so the trace is
  8-connected and `isLine` is never called;
- and `if (legacyMode) return;` at `:153` fires after the first `traceEdge`, so the inner-hole
  retry loop at `:151-169` runs exactly once.

So connectivity is decided by whether the caller passed thresholds, not by a connectivity
argument — the kind of coupling a reimplementation gets wrong by choosing the reasonable
default. `wand.py` builds the one path this caller takes and names the other five.

## One vectorisation, and why it is faithful rather than close

The watershed is mostly unvectorisable *by construction*: `cleanupMaxima`'s next flood depends
on the marks the last one left, `cleanupExtraLines` reads the pixels `removeLineFrom` is
rewriting, and `processLevel`'s whole point is a dilation constrained by pixels earlier passes
set.

**`processLevel` is the exception, and `:1279-1280` is why.** The pixels are not set to 255
until every point in the level has been judged, so the 3x3 index of *every* point in one call
is computed against the same frozen image. Computing them together is therefore not an
approximation — and that same deferred write is what makes one pass a simultaneous dilation,
which is what the `{7,3,1,5,0,4,2,6}` pass sequence exists to work around.

It was a per-pixel loop first, and it was **74% of the ticket's runtime** — 10996 calls, 5.2 s
of 7.0 s for 56 segmentations. The two orderings ij1 relies on both survive: the kept points
are compacted to the front of the region in raster order (a boolean mask preserves order, and
ij1's `nUnchanged <= i` means its in-place write never overtakes its read), and
`setPointList` keeps ij1's deliberate `(width*height+2)/3` cap so an overflow raises here as
it would throw there.

The other honest speed-up was **deleting a copy**: `deleteEdgeParticles` builds one `Wand` for
the whole border walk, and ij1's `Wand` holds the processor's own `byte[]`, so each trace sees
the deletions the earlier ones made. `np.frombuffer` on a `bytearray` **aliases**, so PyFiji's
wand shares the buffer rather than imitating the sharing. The first version refreshed a copy
per particle, which was both slower and one step further from ij1.

## What the mutation pass earned

`build/mutate107.py`, 100 mutants over the ten methods, the wand and the filler. The pass is
answering a narrower question than usual: 320 rows compare only a digest and a nonzero count,
so a mutant either changes the mask or it does not — and what that measures is **which lines
the seven specimens reach at all**. That is the trap #85 fell into from the other side: it
found `:513` inert for the trivial reason that every `SEGMENTED` row refused.

**71 of 106 killed, and 7 of those by non-termination.** The 35 survivors are five
different things, and reporting one number would hide all five.

### It found a claim in this ticket's own code that was false

`polygon_filler.py`'s header said *"the `1e-8` is load-bearing — drop it and a wand outline
loses or gains its entire left column"*. Seven filler mutants survived, including that one,
and the reason is a single measured fact: **a wand-traced outline is rectilinear, so every
edge in the table is vertical and every slope is 0.0.** Distinct `eslope` values across all
36 polygons the specimens trace: `{0.0}`. With slope 0, `ex` is an integer plus a whisker and
`(int)(k + 1e-8 + 0.5)`, `(int)(k + 0.5)` and `(int)(k - 1e-8 + 0.5)` all give `k`; the
per-row advance adds nothing, so `updateXCoordinates` never disorders the list and
`sortActiveEdges` is never re-entered; and both clamps sit exactly on their bounds because
the mask is sized from the same vertices.

So seven survivors are **one** finding, the header is corrected, and
`test_every_edge_of_a_traced_outline_is_vertical_with_slope_zero` asserts the *cause* rather
than the seven effects — so a future caller with a diagonal edge fails a test whose message
says those lines have become load-bearing.

Two `Wand` survivors have the same shape: `:263`'s closing `addPoint` never fires, because
the walk always ends on its first vertex (measured: `xpoints[0] == xpoints[npoints-1]` on all
36 traces). ij1's belt and braces, inert for a rectilinear outline.

### It confirmed a whole block is unreached, and that is one fact not six

Six mutants of `watershedSegment`'s `:1191-1223` all survived — the "unreached pixels are
promoted one level down" block, in both directions (never promote, promote everything,
border-only, the neighbour test, the task-list extension, the empty-level skip). They cannot
disagree with each other, so the honest reading is that **`remaining > 0` after a level's
dilation never happens on these seven specimens**: the constrained dilation always exhausts
every level. That in turn is why four of `cleanupExtraLines`' internals survive — there is
nothing stranded for it to prune beyond single one-radius line ends.

Wanted, and it is one specimen: an image with a genuine **local minimum inside a particle** —
a doughnut, or a blob with a dark core. That is the input `watershedSegment`'s own comment is
about ("would make it very slow for some images") and neither #85 nor #107 built one.

### Three survivors say the rescale's *granularity* is not observable here

`make8bit`'s EDM clamp, its EDM `minValue`, and its use of the threshold as `minValue` all
survive. Each changes how the 1..254 levels are spaced, and none moves these specimens'
segmentation lines — because a watershed depends on the level *ordering*, and re-quantising
does not reorder anything unless it merges or splits a level that a saddle sits on. Wanted: a
specimen whose saddle falls between two adjacent rescaled levels.

### Seven survivors are provably inert, and two of them explain what a constant is *for*

These stay transcribed and unasserted, per `CONTEXT.md`'s standing resolution — name the
redundancy, never assert the redundant line:

| mutation | why it cannot matter, in ij1 either |
| --- | --- |
| `Math.round` → `rint` | `:845`'s offset puts every rescaled value at `k + 0.5 - 253e-6`, a whisker *below* the tie. So round-half-up and round-half-even agree — and dropping the whisker (`:845`) **is** killed. The mutant is what shows the `1e-6` is there for the tie, not for the clamp. |
| the rescale floor is 0 not 1 | `raw >= minValue` for every pixel that reaches the arm, so `v >= 1` always. Below-threshold pixels are zeroed by a later line that wins. |
| the rescale ceiling is 255 not 254 | `(globalMax-offset)*factor` is exactly `253.5 - 253e-6`, so `v` tops out at 254 and the `else 254` arm is unreachable. That is what the offset is engineered for: exactly 253 levels between 1 and 254. (Reachable for an EDM whose distances exceed 253 — a specimen gap, not an inert line.) |
| NaN → 0 not propagated | zero span ⇒ `globalMax == globalMin` ⇒ `maximumPossible` false ⇒ `nMax == 0` ⇒ every pixel `MAX_AREA` ⇒ every pixel 255. So the NaN's *value* is always overwritten; the handling exists to stop Python **raising**, not to get a byte right. |
| the kept points lose their raster order | a corollary of the vectorisation argument above: `processLevel` judges every point against a frozen image, so nothing in a pass depends on the order within it. Compacting them *at all* is killed; their order is not observable. |
| the wand sees a stale copy | particles are separated by 0s after `watershedPostProcess`, so a trace cannot reach a neighbour, and the caller's `pixels[...] != 0` test is against the live bytes — so an already-deleted particle is never re-entered. |
| an empty outline still deletes | `wand.npoints == 0` is ij1's own "wand error" diagnostic, and the caller has already read the pixel as 255, so the wand always finds a border. |

### And four are ordering or guard questions the specimens do not ask

`cleanupMaxima`'s two `ELIMINATED` guards, its **high-to-low walk order** (which surprised
me — reversing it changes nothing here), `nRadii`'s diagonal asymmetry, `postProcess` keeping
254, and `:540`'s EDM skip. The last one is worth its own sentence: it survives because
`cleanupExtraLines` on an EDM finds nothing to prune, which is *exactly* ij1's stated reason
for the guard — so the mutant confirms the comment rather than exposing a gap, while the
other direction (never call it) is killed.

### Two things the harness itself had to learn

**A mutant can make the code not terminate, and one here reached 32 GB of RSS.** `Wand._inside`
answering True out of bounds leaves `traceEdge` walking off the image with nothing to close the
loop, so `addPoint` doubles its arrays forever. Seven mutants are non-terminating and all seven
are in `Wand` — a boundary walk is the one shape where an off-by-one is an infinite loop rather
than a wrong pixel.

**Killing the first run lost every result**, because the harness printed only at the end and
restored the file in a `finally` the kill never reached — so it also left a mutant on disk, and
the next command to touch the tree was a `--compare` that timed out for a reason with no
connection to its own subject. `build/mutate107.py` now takes a per-mutant timeout (a suite that
does not finish has not passed, so a timeout scores as killed **with its own label**, because
"killed by hanging" is weaker evidence than "killed by a wrong digest"), journals each verdict
flushed per line, and supports `--resume`. Any mutation harness over loops wants all three.

## One thing the ticket pointed at wrongly

> **`float_processor.java_float` and `java_int` are the tools**, for the reason #85's module
> docstring gives at length: the arithmetic is float32 and the casts truncate toward zero.

True of the maxima half and **false of `make8bit`**, which is the one method the ticket named
them for. `offset` and `factor` are `double` at `:845-846`, `rawValue` is a `float` that
widens on contact with them, and `Math.round` returns a `long` — so the rescale is float64
arithmetic followed by a *rounding* rather than a truncation. Narrowing it to float32 with
`java_float` would have moved values near a level boundary, and rounding with `java_int`
would have truncated where ij1 rounds. The float32 that matters arrived upstream: `values`
is already `java_float(plane)` from `find_maxima`.

Recorded because it is the shape `CONTEXT.md`'s twenty-second caution warns about from the
other side — a ticket stating its own mechanism — and because the guidance is right four
lines earlier and wrong here, which is the hardest kind to notice.

## What #85 predicted correctly

Three of its notes were load-bearing and worth confirming rather than quietly relying on:

- **`excludeEdgesNow` is deliberately false for `SEGMENTED`** (`:513`). #85 called this line
  inert and said the watershed was what would make it testable. It is: two mutants of it are
  killed, and `test_excluding_edges_on_a_segmentation_happens_after_the_watershed` asserts the
  *direction* as well as the fact — had the flag reached `getSortedMaxPoints`, the edge maxima
  would never have been marked and the watershed would have **merged** their particles into
  their neighbours rather than deleting them, so the pixel count would have moved the other way.
- **`nMax==0` fills `MAX_AREA` without `PROCESSED`** (`:772`). #85 named `make8bit` and
  `cleanupMaxima` as the only readers of that bit, and both read it here.
- **`make8bit` is where `near16` earns its place.** The `(int)` cast on a rescale computed from
  the wrong extreme shows on a specimen whose values sit near the ceiling and nowhere on an
  8-bit one. Six of the `make8bit` mutants are killed only by `near16` or `edm32`.

## What is still not built

- **`ij.gui.PointRoi`** for the `Point Selection` output — still the sharpest gap in this
  class, because `dialogOutputType` starts there (`:65`), so a first click with the dialog
  untouched asks for the one output the row cannot draw. ~~**`ij.measure.ResultsTable`** for
  `List` and `Count`~~ — **built** as
  [#122](https://github.com/aseeber/PyFiji/issues/122)'s `results_table.py`; those two rows
  now refuse on `Analyzer`'s displayed process-wide table and `rt.show`, not on the class.
  Neither costs any arithmetic: all three share `analyzeAndMarkMaxima`'s `displayOrCount`
  coordinates.
- **`PolygonFiller`'s float arm**, and with it `Roi.getMask()` for every non-traced subclass.
  The **oval** subclass left with [#121](https://github.com/aseeber/PyFiji/issues/121) and is
  **built** — `oval_mask.py`, and `mask_of` answers for it. What stays here is the float arm
  and the polygon family, which has no ticket.
- **The watershed's escape key.** `IJ.escapePressed()` at `:1177` is the only way
  `watershedSegment` returns false, which is the only way a `SEGMENTED` `findMaxima` returns
  null with maxima present. ADR 0009's thread exists but nothing can interrupt it, so the
  check is named rather than written — the shape `CONTEXT.md` warns about twice.
- **`IJ.debugMode`'s "Segmentation Movie"** (`:1123-1128`, `:1216-1219`), a stack of selected
  levels. A diagnostic, and the levels it picks (`level>170 || level>100 && level<110 ||
  level<10`) are hard-coded for an EDM.
- **The 32 other `ij/plugin/filter` classes**, which the ticket put out of scope and which
  `PlugInFilterRunner` can now drive as soon as any of them is transcribed.
