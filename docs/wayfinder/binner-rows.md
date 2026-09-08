# The class was the cheap half: one row, forty lines of binning, and three statements of `setProcessor2`

`ij.plugin.Binner` backs exactly one row, `Image ▸ Transform ▸ Bin...`
([#353](https://github.com/aseeber/PyFiji/issues/353)). It runs as of that ticket, it
refuses nowhere a click can reach, and no new mechanism name was declared.

**No Fiji was launched and no reference was built.** The ticket's *What it owes* asks for
one purpose-built reference, because the row is at the specimen-dependent tier. It bought
none, and the reason is not the loop's refusal to take the desktop:
`docs/wayfinder/command-effects.tsv:224` already carried a digest of **every binned slice
on both specimens**, and `image_window.frame_size` already derived the frame the row
re-packs to. Both halves of the cell were committed before the class existed.

The finding is the split between them. The bin itself is forty lines of block arithmetic
and it reproduced the recorded digest on the first run of both specimens. What the row
actually needed was in `ImagePlus`.

## 1. What the reference said before anything was transcribed

| label | arg | tier | outcome | what the cell holds |
| --- | --- | --- | --- | --- |
| `Bin...` | `(none)` | specimen-dependent | `OK` on a and b | six keys, one of them a stack digest |

`command-effects.tsv:224`, both `after` columns:

    a   img.w=32; img.h=32; img.px=de6cb1e3; img.roi=none; img.thr=none; img.win=1564,137,202,114
    b   img.w=48; img.h=32; img.px=43be578a; img.roi=none; img.thr=none; img.win=1564,137,186,114

Six keys and no seventh. Three of them are the row's own work — the two dimensions and the
pixels — and **three are things that happened to the image because its stack was
replaced.**

`img.n` is in neither column, which is the evidence for the Z factor being 1 on the arm the
harness drove: 17 slices in and 17 out for a, 16 and 16 for b. `showDialog:255-279` is why
— `xshrink=2, yshrink=2, zshrink=1, method=AVERAGE` are the defaults, and the harness's one
click accepts every one of them.

## 2. The oracle, and it needed no launch

`tools/command_survey.specimen_planes` builds both specimens from
`command_effects.js`'s own formula, and `stack_digest` is the harness's own `stackDigest`.
So the whole comparison is arithmetic on this side against eight hex characters Fiji
recorded on the other, with nothing between them that could have moved to fit.

A 2x2 average bin of specimen a, done in numpy off `Binner.java`'s own accumulation order,
produces `de6cb1e3` — before a line of `ij1/binner.py` existed. That probe is what made the
ticket worth taking as a build rather than as a reading, and
`tests/test_binner.py::test_the_whole_cell_matches_fijis_own` is the shipped form of it:
six keys per specimen, `cs.observable(keys) == recorded`.

Re-derive it with:

```bash
.venv/Scripts/python.exe -m pytest -q tests/test_binner.py
```

**The pre-state is asserted too.** `test_the_specimen_is_fijis_own_before_the_row_runs`
checks `d3ad2131` before the row runs, because a matching `after` digest could otherwise be
two errors cancelling — `tests/test_fft.py` and `tests/test_analyzer.py` both open the same
way, and the precondition's pixel edit at (0,1) is exactly the kind of detail that would
make a specimen wrong in a way the bin hides. It does hide it, as it happens: the edited
pixel is 18→19 inside a block that averages to 73.75 either way and rounds to 74 both
times. The before-side assertion is what notices.

## 3. The three statements the row needed and `set_stack` did not have

`Binner.run:34` is `imp.setStack(imp2.getStack())`. In ij1 that ends at
`setProcessor2(title, newIP, newStack)` (`ImagePlus.java:852`), and the processor it hands
over is `newStack.getProcessor(currentSlice)` (`:846`) — one `ImageStack.getProcessor` has
just built, carrying a colour model and a display range and **nothing else**
(`ImageStack.java:307-335`). Three consequences, and `image_plus.set_stack` carried none of
them:

| the cell's key | ij1's line | what PyFiji had |
| --- | --- | --- |
| `img.roi=none` | `if (dimensionsChanged) roi = null;` (`:792`) | `set_processor` transcribed it; `set_stack` did not |
| `img.thr=none` | the processor that held the threshold was replaced (`:846`) | ADR 0007 keeps the pair on the **image**, so nothing dropped it |
| `img.win=…202,114` | `win.updateImage(this)` (`:879-880`) | no window call anywhere in `ij1/` |

The middle one is the interesting one, because it is the shape ADR 0007 produces rather
than a missing line. In ij1 the threshold is a field of `ImageProcessor`, so losing it on a
`setStack` is not a rule anybody wrote — it is what happens when the object holding it goes
away. PyFiji holds it on `ImagePlus`, so the same behaviour has to be an **assignment**,
and it has no condition on it: a same-size stack loses the threshold exactly as a resized
one does. `test_set_stack_drops_the_threshold_whatever_the_dimensions` is that, and it is
the one of the three that a dimensions-changed guard would have got wrong.

Two arms of `:824-892` are still absent and named at the call site: `sliderChange`
(`:835-842`), which asks the window for its scrollbar count and takes the same branch when
a stack crosses the one-slice boundary, and the window **replacement** at `:867-878`, which
swaps a plain window for a `StackWindow` and is a constructor `ij1/` has no toolkit to
call. Neither is reachable from a row that keeps the slice count on both sides of one.

## 4. The frame gets wider as the image gets smaller

`img.win=1564,137,170,146 > 1564,137,202,114` is the term that looks wrong. Same origin, 32
px shorter, and 32 px **wider**, for an image that halved in both directions.

Both halves are ij1's and both were already derivable here:

* **The origin does not move** because `updateImage` calls `setLocationAndSize(true)` and
  `:245-246` is `if (!updating) setLocation(x, y)`. The cascade advances and the result is
  discarded. `command_survey._Window.update_image` re-derives through the same `show`
  closure and keeps its own origin, which is that line.
* **The width grows** because of `small_image_margins`. `getInsets` pads any image narrower
  than `MIN_WIDTH` out to it, half on each side — so a 32 px image is given 48 px of margin
  a side where a 64 px one is given 32, and the frame is 32 px wider for being 32 px
  smaller.

`image_window.frame_size` — #43's derivation, built so `img.win` could be checked against
arithmetic rather than against a copied string — answers all four numbers:

    frame_size(64, 64, 1.0, (17,)) == (170, 146)      specimen a, before
    frame_size(32, 32, 1.0, (17,)) == (202, 114)      specimen a, after
    frame_size(96, 64, 1.0, (17,)) == (154, 146)      specimen b, before
    frame_size(48, 32, 1.0, (17,)) == (186, 114)      specimen b, after

so the whole term is a join between a derivation that predates the class and a cell that
predates it too. `test_the_recorded_frame_is_the_derivations_own` is the join.

**`updateImage` is now on all three implementations of #295's window protocol** —
`ij1/image_window.ImageWindow` (which computes AWT's frame), `ui/image_window.ImageWindow`
(which computes Qt's), and `command_survey._Window` (which computes neither and holds a
rectangle). The `_Window` docstring's claim that *"`ij1/` never calls into it"* is struck
there rather than quietly edited — **and it was already false**: `zoom.py:279` and `:294`
read `imp.win.bounds()`, which `_Window` cannot answer at all, its `bounds` being an
attribute where the protocol's is a method. That is why `Image ▸ Zoom`'s eight rows are
driven against a real `ImageWindow` in `tests/test_zoom.py` instead of through this
harness. The sentence was describing what the stand-in had been asked for and stating it as
a property of the tree; what #353 adds is the first call it has to **answer**.

`ImageCanvas.updateImage` (`ImageCanvas.java:112-121`) came with it: seven statements that
re-read the image's size and drop the magnification back to 1. Without them a window would
keep drawing a 32x32 image through a 64x64 source rectangle, which is a state no assertion
on the frame would catch — `test_the_canvas_re_reads_the_image_and_drops_back_to_1x` is
why it is asserted separately.

## 5. Three places a careful reader would write something other than what ij1 does

Nothing measured reaches `MEDIAN`, `MIN`, `MAX` or `SUM`, so what grades them is the source.
Three of them are transcribed against the grain and each has a test whose *only* job is to
fail if somebody tidies it.

**`getMedian` is not a median** (`:188-216`). It zeroes the largest value `halfsize+1`
times and returns the largest of what is left. For the default 2x2 block that removes three
of four and returns **the minimum**; for a 3x3 block it removes five of nine and returns the
**fourth** largest, one below the median.

**And its search floor is `0f`, not `-Float.MAX_VALUE`** (`:200`). A block with no positive
member never selects anything: `mj` stays 0 and `pixels[0]` is overwritten with zero on
every pass. The final scan then starts at `-Float.MAX_VALUE` and finds that zero — so **a
32-bit block of entirely negative pixels bins to 0, a value none of its members held.** A
real median of `-1, -2, -5, -9` is -3.5 and the minimum is -9.
`test_an_all_negative_block_bins_to_a_value_it_does_not_contain` is the assertion that
decides the transcription: writing the loop with a `-Float.MAX_VALUE` floor, which is what
a reader fixing an apparent slip would do, returns -2 instead — and every 8-bit test in the
file still passes.

**The method guard is off by one** (`:147-148`):

    if (method<0 || method>methods.length) method = AVERAGE;

`methods.length` is 5 and the legal values are 0..4, so `method==5` passes the guard,
matches none of the five branches at `:156-165`, and every output pixel keeps the zero
`createProcessor` left there. A `>=` would have made it average. The negative half of the
same guard works, which is what makes this *off by one* rather than *broken*.
`showDialog:264-265` has the same `>` against the same length on the same field, so an
out-of-range method reaches the dialog too and is not reset there either.

**`setf` has no clamp on either integer arm.** `ByteProcessor.setf` is
`(byte)(value+0.5f)` (`:270-272`) — Java's `(int)` truncates toward zero and `(byte)` then
keeps the low eight bits. Four white pixels summed with no `maxValue` give 1020.5, which
lands as **252**, not a saturated 255. Reached only through `shrink_processor`, because
`maxValue` is set by the `ImagePlus` overload alone (`:50-58`); through the row's own door
the same block gives 255.
`test_sum_saturates_through_the_image_door_and_wraps_through_the_processor_one` asserts
both, side by side, because either alone reads as an accident.

**Two arms raise rather than pretending.** Both are in the module's `NOT`-transcribed
section and neither is on the route a click takes:

* `shrink:62-65` inverts an inverting-LUT slice, bins it, and inverts the *result* back —
  through `ImageProcessor.invert()`, which has no spelling anywhere in PyFiji. It is also
  worth naming what ij1 does there: it inverts the **source** processor in place and never
  restores it, so `Binner.shrink` destroys the pixels of any inverting-LUT image handed to
  it as public API. `run` cannot show it, because `setStack` replaces the damaged stack on
  the next line.
* `shrink:72-84` z-bins a multi-channel hyperstack by splitting it with
  `ChannelSplitter.split`, a named absence of its own since `filters3d.py:288-310`.
  `rgb_stack_merge.merge_channels` is the half that exists.

## 6. The dialog lays out under the font and refuses under the zero measurer

`tests/test_printer.py` enumerates five dialogs and both measurers they were driven under.
This one goes a way round none of the five does.

| dialog | real measurer | zero measurer |
| --- | --- | --- |
| `FFT Options...`, `Add Selection...`, `Plots...`, `Roi Defaults...` | refuses | refuses |
| `Page Setup...` | refuses | packs |
| `Image Shrink`, stack arm | **packs** | **refuses** |
| `Image Shrink`, single-image arm | refuses | refuses |

The stack arm is the one that matters, because both specimens are stacks and that is the
state a click on the reference's image would be in. It packs under
`fonts.java_string_bounds_width(text, 12)`, which is ij1's own measured advances at the
font a `GenericDialog` has.

Under the zero measurer it refuses on a `Panel` wanting 43 px where zero-width labels leave
the columns 42 — so the refusal is the **measurer's** artefact rather than the dialog's,
and a test that only ever used `zero` would have reported this row as unbuildable. That is
worth writing down because three earlier files call their refusals *measurer-independent*
and #308 already retired that phrase once from the other direction.

**The single-image arm does refuse, and the widget that does it is the one this row adds
there.** `showDialog:267-270` puts *This command supports Undo* on the dialog only when the
image is not a stack, and that `Label` spans both columns at 182 px where they give 166 —
#324's `GridBagLayout's column-growth pass`, a sixth dialog reaching an absence
`generic_dialog` already declares — after the five `tests/test_printer.py` enumerates.
#308's residue predicted exactly this shape: *"a dialog
with a conditional widget is a candidate for this pass, and only a real measurer can tell."*

It is asserted rather than repaired, which is `tests/test_fft.py`'s way with
`Add Selection...`: the day somebody transcribes the growth pass, that test is what says
the row came with it.

## 7. What #353 left behind

* **`ImagePlus.set_stack` still names two absences**, `sliderChange` and the window
  replacement (§3). The first is reachable — a bin with a z-factor equal to the stack's
  depth is the shortest route — and what it would need is a `n_scrollbars` reading in
  #295's window protocol, which two of the three implementations already have under two
  different names.
* **`ui/image_window.ImageWindow.update_image` does not remove a band.** ij1's
  `:490-498` removes the scrollbars from a stack that has become a single image, and the Qt
  window has `add_scrollbars` and no inverse. The ij1 twin does draw that arm, so the two
  implementations of the protocol now disagree on one branch — recorded here rather than
  fixed, because fixing it is `ui/stack_window`'s ticket and no row measures it.
* **`ImagePlus.set_processor` does not drop the threshold**, where `set_stack` now does.
  That asymmetry is ij1's rather than an oversight: `setProcessor` is handed a processor by
  its caller and a caller may hand it a thresholded one, where `setStack` always installs
  one `ImageStack.getProcessor` just built. PyFiji's `set_processor` takes raw pixels and
  cannot tell the two apart, so it keeps what the image had. If a row ever measures that,
  this is the paragraph to start from.
* **`image_stack.set_stack` cannot express a change of depth.** It reshapes the incoming
  slices against the counts the image still reports, so a 4-slice image cannot be given a
  1-slice stack through it — which is why `Binner.shrink`'s z arm builds its own `Stack` and
  why `test_a_stack_binned_to_one_slice_loses_its_selector` goes through
  `ImagePlus.set_stack` directly. ij1 has no such limit, because its dimensions are fields
  and PyFiji's are the shape of the plane source.
