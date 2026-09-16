# Four rows whose reference never reached the class, and an oracle in the javadoc

`ij.plugin.filter.EDM` backs four rows of `Process ▸ Binary` — `Distance Map`,
`Ultimate Points`, `Watershed` and `Voronoi` — and
[#351](https://github.com/aseeber/PyFiji/issues/351) is the ticket for all four. All four run
as of that ticket, none refuses, and **no new mechanism name was declared**.

No Fiji was launched and no reference was built.
`docs/wayfinder/command-effects.tsv:292-295` already held a measured cell for every one of
the four, on both of ADR 0014's specimens — and every one of those cells records the same
refusal, three statements into `setup`, before the class does any work at all. So the
reference asserts the guard and nothing else, and what grades the 280 lines under it is
`EDM.java:38-43`: the class's own statement of its error against a full calculation, read as
a two-sided test against a brute-force exact distance map. `tests/test_edm.py` is both
halves.

## 1. What the reference said before anything was transcribed

| label | arg | tier | outcome | what the cell holds |
| --- | --- | --- | --- | --- |
| `Distance Map` | `edm` | invariant | `THREW` | `log=… 8-bit binary image (0 and 255) required.`, both specimens |
| `Ultimate Points` | `points` | invariant | `THREW` | the same line, both specimens |
| `Watershed` | `watershed` | invariant | `THREW` | the same line, both specimens |
| `Voronoi` | `voronoi` | invariant | `THREW` | the same line, both specimens |

Four rows, two specimens, eight cells, one message — and the changed-key set of every one of
them is exactly `wins`, `log`, `threw`. No `img.px`, because no pixel moved.

The message is `EDM.java:131`, inside `setup`:

    if (imp != null) {
        ImageProcessor ip = imp.getProcessor();
        if (!ip.isBinary()) {
            IJ.error("8-bit binary image (0 and 255) required.");
            return DONE;
        }

`PlugInFilterRunner.java:48-49` calls `setup` **before** `checkImagePlus` and returns on
`DONE`, so nothing downstream ran: no `imp.lock()`, no `showDialog`, no snapshot, no
`run(ip)`, and no `setup("final", …)`. That last one matters for reading the table:
`macro-fork.tsv:292-295` files all four rows under
`structural:setup-dialog@EDM.showDialog:152`, and **no measured run reached that line**. The
attribution is static — which is what its `refused` verdict column means — and the fork it
names is `IJ.setupDialog`'s *Process all N images?* and nothing else, because EDM builds no
dialog of its own: `showDialog` is a `pfr` assignment, two unread locals, one call, and an
output-stack branch.

Why both specimens fail one guard, when the sibling `Binary` rows differ between them:
`ip.isBinary()` is `ImageProcessor.java:2841-2844`, a flat `return false`, overridden in
exactly one class (`ByteProcessor.java:1281-1288`, a raw loop over `width*height`). Specimen
a is 8-bit but carries a 51-199 threshold and intermediate greys; specimen b is 16-bit and is
refused **without a pixel being read**. `Binary` defers the same test to `showDialog`, so its
rows reach `wrongType` first and their cells disagree between the two specimens — one line's
difference in where a guard sits, visible in the reference two rows apart.

**The message does not identify the class.** `ij/plugin/filter/FractalBoxCounter.java:74`
raises the identical string from the identical `ip.isBinary()` test, and
`Analyze ▸ Tools ▸ Fractal Box Count...` records it in `command-effects.tsv`. What separates
the two cells is a term EDM's does not have: `FractalBoxCounter` calls `imp.deleteRoi()`
**before** the guard (`:72`), so its cell carries `img.roi=none` and its tier is
`specimen-dependent` where all four of these are `invariant`. A row that refuses is not
automatically side-effect free, and whoever takes `Analyze ▸ Tools` inherits that one.

## 2. The oracle for the part nothing measured

`EDM.java:38-43`, verbatim:

    The algorithm provides a fast approximation of the EDM, with the deviation from a
    full calculation being between -0.09 and 0. The algorithm is exact for distances<13.
    For d>=13, deviations from the true result can occur, but are very rare: typically
    the fraction of pixels deviating from the exact result is in the 10^-5 range, with
    most deviations between -0.03 and -0.04.

An exact EDM is computable independently — for every foreground pixel, the minimum distance
to a background pixel, by brute force, sharing no line with the transcription — so that
paragraph is a **two-sided** test rather than a claim to be trusted:

* below distance 13 the two must agree exactly, which a broken transcription fails;
* at and above 13 the deviation must be inside `[-0.09, 0]` and must **not** be identically
  zero, which an exact distance transform written in place of ij1's algorithm fails.

**The subtraction order is `exact − approximation`**, and reading it the other way makes the
sentence false. The algorithm proposes three candidate nearest points per pixel — the one
found for this column on the previous line, the one for the previous column on this line, and
the diagonal between them — and keeps the smallest, so it can only ever *miss* the true
nearest point. Every deviation is an overestimate.

Measured on five specimens (`tests/test_edm.py`, §3; re-derive with
`.venv/Scripts/python.exe -m pytest tests/test_edm.py -k deviat`):

| specimen | size | max distance | pixels deviating | deviation |
| --- | --- | --- | --- | --- |
| one disc, r=10 | 32x48 | 10 | 0 | — |
| two overlapping discs, r=9 | 32x48 | 9 | 0 | — |
| 68x68 square | 80x80 | 34 | **0** | — |
| two single-pixel particles | 24x40 | 53.85 | **0** | — |
| one disc, r=35 | 80x80 | 35 | 28 of 6400 | -0.0272, -0.0328, -0.0385, -0.0469 |

Three readings, and the middle one is the useful one:

1. **The bound holds and is not slack.** The worst deviation is -0.0469, half the javadoc's
   0.09, and all four distinct values fall in or beside its *"most deviations between -0.03
   and -0.04"*.
2. **Distance is not what makes it deviate — curvature is.** The square reaches 34 and the
   two-point specimen 53.85, and neither deviates anywhere. So *"exact for distances<13"* is
   a sufficient condition and not a necessary one; what the algorithm needs in order to miss
   a nearest point is a boundary that curves away from the propagation.
3. **The rate the javadoc calls typical is not a bound.** On the big disc it is 4.4e-3, two
   orders above *"in the 10^-5 range"* — and the sentence is still honest, because a solid
   disc filling half its frame is the adversarial case: every deviating pixel is far from the
   background *and* on a curved ridge. Recorded rather than asserted against ij1's figure,
   because *"typically"* is a claim about the images people have.

The nearest deviating pixel of that disc sits at a true distance of **15.23**, so across
19,872 pixels the *"exact for distances<13"* guarantee has no counterexample here. That is
the assertion a wrong transcription fails first: almost every way to get `edmLine` or
`minDist2` wrong moves a *short* distance.

**What is still owed is a reading of ij1's own EDM.** The guard means no committed reference
holds one, and `docs/wayfinder/find-maxima.md:221-223` asked for the same thing in its own
words for `MaximumFinder`'s sake — *"an EDM from `ij.plugin.filter.EDM` itself rather than a
hand-built distance transform"* — because #85 built its `edm32` specimen by hand on what
`find-maxima.md:161-165` records as *"a wrong belief about ij1's EDM"*. A desktop-holding
iteration can now take that reading against `edm.EDM.make_float_edm` on the five specimens
above; nothing in this ticket needs it, because the javadoc's bound is falsifiable without
it.

## 3. Three of the four rows were cheaper than the first

`points`, `watershed` and `voronoi` are `MaximumFinder` applied to the EDM
(`EDM.java:27-28`), and that half was already in the tree.
[#107](https://github.com/aseeber/PyFiji/issues/107) built `watershedSegment`,
`cleanupMaxima`, `make8bit`, `cleanupExtraLines`, `nRadii`, `removeLineFrom`,
`watershedPostProcess`, `deleteEdgeParticles`, `processLevel` and `makeFateTable`, and
threaded `isEDM` through every one of them. **The only route into that flag was a title**:
`MaximumFinder.run:226` infers it as `imp.bit_depth() == 32 and imp.title.startswith("EDM of
")`, and `"EDM of "` is `EDM.TITLE_PREFIX[0]` — a string nothing in PyFiji wrote until this
ticket, and one only the `FLOAT`/`SHORT`/`BYTE` arms of §4 write now. So this is the first
call site to pass the flag as a fact rather than as a guess about a window's name, and each
of the three rows costs six lines on top of `make_float_edm`:

| arg | processType | maxima output | `isEDM` | what the row's output is |
| --- | --- | --- | --- | --- |
| `edm` | 0 | — | — | the EDM, rounded into the 8-bit plane |
| `points` | 2 (UEP) | `SINGLE_POINTS` | true | the EDM at its maxima, 0 elsewhere |
| `watershed` | 1 | `SEGMENTED` | true | the input with the segmentation lines cut into it |
| `voronoi` | 3 | `SEGMENTED` | **false** | the dividing lines, valued; cells 0 |

Two asymmetries are worth reading rather than inferring. `Voronoi` computes the EDM of the
**background** (`:166-168` swaps which value counts as background), negates it so the
watershed starts from minima, and negates it back — and it is the one arm that passes
`isEDM=false`, because the surface it segments is no longer an EDM. And `resetMasked`'s third
argument is `0` for the UEP arm and `-1` for Voronoi (`:181`): one mask, two polarities, so
UEP keeps the value where the maxima are and Voronoi keeps it where the *lines* are.

`Watershed` is also the only argument that adds `KEEP_THRESHOLD` (`:113-115`), and it needs
it: `run:192` sets the invisible binary threshold that `PlugInFilterRunner.java:122-123`
clears for every filter without that flag.

## 4. Four arms of the class are unreachable from a click, and one static is why

`outputType` (`EDM.java:101`) is a private static that starts at `BYTE_OVERWRITE`, and the
whole `FLOAT`/`SHORT`/`BYTE` half of `run` plus all of `showOutput` hangs off it. Its only
two setters in the pinned tree are

    Binary.java:99         Process ▸ Binary ▸ Options...     ij.plugin.filter.Binary
    Selection.java:925     Edit ▸ Selection ▸ Make Band...   ij.plugin.Selection

and when this was written neither row was built. `Options...` was the one row left in this
submenu's invariant backlog group; `Make Band...` is
[#293](https://github.com/aseeber/PyFiji/issues/293)'s. So a click always took the
`BYTE_OVERWRITE` arm, and the other three were transcribed and driven through
`edm.set_output_type` directly — which is what those two rows would do when they arrived. The
`outStack` half of them needs `DOES_STACKS` as well, granted only by the question
`ij.setup_dialog` refuses, so it is transcribed and left unasserted.

> **Half of this section was overturned by
> [#412](https://github.com/aseeber/PyFiji/issues/412), and the half that went is the
> conclusion rather than the measurement.** The two setters are still the only two and
> `Make Band...` is still unbuilt; `Process ▸ Binary ▸ Options...` is built, so a user who
> picks *32-bit* from its *EDM output:* choice moves the static, and three arms of `run` plus
> all of `showOutput` are reachable from the menu. Nothing in this file changed and nothing in
> ij1 changed — a different class's row landed three files away.
>
> What is still true is the sentence about *clicks the reference measured*: both of #412's
> arms drove `Options...` under macro options, where `getNextChoiceIndex` answers the choice's
> own default, which is `outputTypes[getOutputType()]` — the value already in force. So the
> static is reachable and no committed cell has reached it, and the three arms remain
> transcribed and unasserted for exactly the reason this section gives.
> `docs/wayfinder/binary-rows.md` §2; `tests/test_edm.py` asserts both directions.

**`Selection.makeBand` is the second reason to build rather than name.** It runs
`IJ.run(edm, "Distance Map", "")` (`Selection.java:926`) with `Prefs.blackBackground` forced
false and the output type forced to `BYTE_OVERWRITE` around it — ij1 driving this row as a
subroutine. `Make Band...` cannot work until `Distance Map` does, whatever else #293 pays
for. `ij.plugin.RoiEnlarger` is the same story at four sites (`:161`, `:199`, `:239`,
`:263`), through `makeFloatEDM` and `toEDM` rather than through the row.

## 5. What this ticket did not do

**`ip.setBinaryThreshold()` is now transcribed and `ip.isBinary()` is** — as
`image_plus.ImagePlus.set_binary_threshold` and `image_processor.is_binary`, both on the
class ADR 0007 put the state on. So is `ImagePlus.getShortTitle`, for the output titles of §4.
Three small absences, each with one caller.

**The display range a filter sets does not reach the image, and that is not this class's
divergence.** `run`'s `BYTE_OVERWRITE` arm ends in `ip.setPixels(0, floatEdm)`, whose
`ByteProcessor.java:1279` installs the float EDM's range on the processor, and
`ip.resetMinAndMax()` above 255. In PyFiji a filter returns a `Plane` and
`plugin_filter_runner._write_back` copies `pixels` alone, so every processor-level range a
filter sets is dropped — `image_math._reset_unless_byte` is the same shape and shipped first.
Asserted on the returned plane, where it is observable, and named here rather than worked
around.

**`byteFromFloat` (`:395-404`) has no caller in the pinned tree** and is absent rather than
kept as a stub, which is `gaussian_blur.run`'s ruling on ij1's unread `Rectangle roi`.

**`Thread.currentThread().isInterrupted()`** (`:295`, `:308`) is `edm._thread_interrupted`, a
named false test rather than a deleted branch, so the null-return arm and the `interrupted`
field stay reachable from a test.

## 6. One misreading of `IJ.error` at four sites, and one of them is a live divergence

These four rows refuse through a one-argument `IJ.error` and the reference records
`threw=java.lang.RuntimeException: Macro canceled` beside every log line. Reading the tree for
what says otherwise found the same misreading in four places, all of them descended from one
sentence in `ij.Ij.error`:

| site | what it said | what it cost |
| --- | --- | --- |
| `ij.py`'s `error` | *"whether an error aborts is decided by whether it was given a title"* | the rule the other three cite |
| `image_math._parse_and_value` | a bad binary number *"does **not** abort the macro"* | a false claim; the code was right |
| `plugin_filter_runner.wrong_type` | *"the refusal does not abort a macro"* | a false claim, and `command-effects.tsv:284` measures the opposite |
| `new_image.get_size` | *"`IJ.error` with a **null** title, so it does not abort a macro"* | an `IJ.error(None, …)` call — **a real divergence** |

All four read the two-argument body and stop there. The one-argument form is `IJ.java:823-829`
and its last statement is `Macro.abort()`:

    public static void error(String msg) {
        error(null, msg);
        if (Thread.currentThread().getName().endsWith("JavaScript"))
            throw new RuntimeException(Macro.MACRO_CANCELED);
        else
            Macro.abort();
    }

So an `IJ.error` aborts whether it was given a title or not, and `abortMacro` decides only
*where* — inside the two-argument body, or one frame up in the wrapper. What that flag really
gates is `redirectErrorMessages`: at `IJ.java:847-848` an `Open`/`Reader` title cancels the
abort it would otherwise have made, and that arm is not transcribed.

**PyFiji is right about the observable at three of the four sites, by a different route.**
`ij.error(title, msg=None)` aborts when `title is not None`, and a single positional lands in
`title` — so a one-argument call aborts and a two-argument call aborts, which is ij1 on every
call this tree makes. The fourth site is the exception: `new_image.get_size` passes
`IJ.error(None, …)` *deliberately*, on the strength of the sentence above, and that shape
corresponds to no ij1 call at all — ij1's only route to a null title is the wrapper that
aborts afterwards. `NewImage.java:365` is a one-argument call, so ij1 aborts the macro on an
over-two-gigapixel request and PyFiji does not.

**That one is named and not fixed.** It is one character, and it would re-verdict
`File ▸ New ▸ Image...` and its `command-effects` cell — #294's row, not this ticket's. The
docstring at the site now says so, which is
`docs/wayfinder/the-claim-and-the-row.md`'s rule for a divergence found from outside the row
that owns it.

Two committed cells measure the corrected reading, both through the one-argument overload:
`command-effects.tsv:284`'s `Erode`, through `plugin_filter_runner.wrong_type`, and `:292`'s
`Distance Map`, through `EDM.setup`. `tests/test_image_math.py` and `tests/test_edm.py` each
assert `macro.aborted()` now; neither did before.
