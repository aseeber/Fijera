# `File ▸ New ▸ Image...` — what ij1 1.54p actually does

`ij.gui.NewImage` and the five doors `ij.IJ` opens onto it, measured before a line of
[`src/pyfiji/ij1/new_image.py`](../../src/pyfiji/ij1/new_image.py) was written.
[#93](https://github.com/aseeber/PyFiji/issues/93).

- **References:** [`new-image-reference.tsv`](new-image-reference.tsv) — 934 rows, 44 columns,
  16 groups (922 `OK`, 2 `NULL`, 9 `THREW`, 1 `POINTER`);
  [`new-image-dialog.tsv`](new-image-dialog.tsv) — 43 rows of `showDialog`, in its own JVM;
  [`new-image-oom.tsv`](new-image-oom.tsv) — 28 rows at a stated `-Xmx`.
  Two of the sixteen groups and eleven of the 934 rows exist **because the mutation pass asked
  for them**, which is §11.
- **Environment:** [`new-image-env.tsv`](new-image-env.tsv) — `ijPrefs` and `props` both empty
  at **all three** of #92's readings, plus the seven flag constants and the heap the masked
  memory message hides.
- **Generator:** [`tools/new_image_reference.js`](../../tools/new_image_reference.js) under the
  bundled JRE's `jjs`, with **no Fiji running and nothing opened**
  ([`measuring.md`](../agents/measuring.md) §3).
- **Diff:** `python tools/new_image_survey.py --compare` — 1005 rows, 25,717 cells: **964 rows
  agree, 0 disagree**, 1 cell diverges by decision, 41 refuse by name.

The row is `ij.plugin.Commands("new")` at `Ctrl+N`, `IJ_Props.txt`'s `new01`
([`command-inventory.tsv`](command-inventory.tsv) line 3).

## 1. The row and the call sites share a mechanism, not a class

This is what the ticket was raised to say and it held up. `File ▸ New ▸ Image...` is
`Commands.java:18-22`, whose whole body is `new NewImage()` — the dialog. `smFRETSpotFinder`'s
three calls are `IJ.createImage(title, "16-bit black", w, h, 1)`, a **separate static**
(`IJ.java:2297-2322`) that parses a type string into a bit depth and an options bitfield. Both
end in `NewImage.createImage`, which is **nobody's `klass`** in the inventory — so no earlier
row's build could have reached it, and none had.

Two consequences that only show up once both doors are measured side by side.

**The menu row cannot check memory and cannot sign an int.** `openImage:451` passes `gfill` —
the `Fill with:` choice **index**, 0..3 — where `open`'s signature says `options`. So bits 3
(`CHECK_AVAILABLE_MEMORY`, 8) and 4 (`SIGNED_INT`, 16) are unreachable from a click, and two
whole behaviours of the class belong to `IJ.createImage` alone. Neither method's signature says
so.

**The default fill is different through the two doors.** `IJ.createImage`'s `options` starts at
`FILL_WHITE` and is reassigned to `FILL_BLACK` only for 16- and 32-bit (`:2307-2309`), so a bare
`"8-bit"` is **white** and a bare `"16-bit"` is black. The seven-argument hyperstack overload's
javadoc calls black *"the default"* — true only because that overload **appends the word
itself** (`:2338-2339`). Measured: every `ij5` row for `"8-bit"` has `firstrow` of `-1`s, and
every `ij7` row for the same string has zeros.

## 2. `White` is not a pixel value on half the bit depths

The four names on the `Fill with:` choice are not four ways of writing a number.

| fill | 8-bit | 16-bit | 32-bit | RGB | 32-bit int |
|---|---|---|---|---|---|
| **White** | 255 | **zeros + inverted LUT** | **zeros + inverted LUT** | `0xffffffff` | **zeros** |
| **Black** | 0 | 0 | 0 | `0xff000000` | **zeros** |
| **Ramp** | truncated | **rounded** | exact divide | `(byte)` cast + 3 masks | `MIN + i*inc` |
| **Noise** | add 127, sd 31 | add 32767, sd 7940 | sd 1 | three channels | **unseedable** |

`createShortImage:298-299` and `createFloatImage:346-347` leave the pixels at zero and call
`ip.invertLut()` instead. So a 16-bit white image's **stack digest is identical to a black
one's** and only the palette differs — which means a transcription that wrote 65535 would fail
the digest, and one that wrote nothing and forgot the LUT would pass every pixel column. The
reference's `invlut` and `palette` columns are the only witnesses, and
`test_white_is_an_inverted_lut_on_two_of_the_four_bit_depths` asserts both halves.

`createIntImage` has **no white and no black arm at all** (`:222-239`): both fall through the
switch, so two of ij1's four fill names mean *nothing* there. Measured — the `signed` group has
identical digests for `WHITE`, `BLACK` and `OLD_WHITE`.

### The four ramps are four formulas

Width 4 separates all four, which is why it is in the shape list:

```
8-bit    (byte)((i*256.0)/width)                 0, 64, 128, 192      truncates
16-bit   (short)(((i*65536.0)/width)+0.5)        0, 16384, 32768, 49152   rounds
32-bit   (float)((i*1.0)/width)                  0, 0.25, 0.5, 0.75   double divide, one narrowing
RGB      r=g=b=(byte)((i*256.0)/width) then      0xff000000, 0xff404040,
         0xff000000 | ((r<<16)&0xff0000) | …     0xff808080, 0xffc0c0c0
```

**The RGB one is the finding.** `r`, `g` and `b` are declared `int` and assigned a `(byte)`
cast, so for `(i*256.0)/width >= 128` they go **negative** — and the three masks are what put
them back. Drop any one and the sign bits smear into the neighbouring channel; the third and
fourth entries above are the ones that would be wrong. Nothing in the source comments on it.

Width 3 is what separates truncation from rounding on the byte ramp (`0, 85, 170`), and 255,
256 and 257 straddle the point where the cast wraps.

## 3. Two of the five creators dereference the null they just assigned

The sharpest finding, and it took the memory check to reach.

```java
if (slices>1) { boolean ok = createStack(...); if (!ok) imp = null; }   // :301-304
imp.getProcessor().setMinAndMax(0, 65535);                             // :305
```

`createShortImage` and `createFloatImage` both push a **default display range** after the
guard, so when `createStack` refuses — which it does when `CHECK_AVAILABLE_MEMORY` is set and
the request will not fit — the next line throws `NullPointerException` instead of returning the
null its three siblings return. Measured, `mem` group:

```
bd=8   1000x1000x1000000  NULL
bd=16  1000x1000x1000000  THREW java.lang.NullPointerException at NewImage.createShortImage:305
bd=32  1000x1000x1000000  THREW java.lang.NullPointerException at NewImage.createFloatImage:354
bd=24  1000x1000x1000000  NULL
```

It is exactly the two creators that have a line after the guard, which is why the defect is
where it is rather than anywhere. Reproduced rather than repaired (ADR 0005), with ij1's line
order kept so the raise happens for ij1's reason; Python's `AttributeError` stands in.

And `createFloatImage`'s guard is `if (fill!=FILL_NOISE)` (`:353`), so a **noise** fill returns
the null instead of raising. One creator, two answers, decided by the fill.

### Three failure shapes in one class

`createImage` throws only for a bad bit depth (`:397`). An over-large *area* is an `IJ.error`
and a `-1` from `getSize` which every creator turns into a null. A memory refusal is a null or a
`NullPointerException` depending on which creator. So the same method answers a bad request
three different ways, and the `odd`, `getsize` and `mem` groups are one each.

`getSize`'s boundary is measured rather than reasoned: 46340² = 2147395600 passes and
46341² = 2147488281 does not, because `(long)width*height` is a long multiply and the cast is
on the first operand only.

## 4. The noise fills are diffable, and exactly one is not

`ImageProcessor.noise` reads a **static** `seed` set by `setRandomSeed` and clears it to NaN on
use (`ByteProcessor.java:872-877` and its three siblings). So one seed before the call makes the
whole fill reproducible — and that is what lets the noise arms be compared **pixel for pixel**
instead of statistically. The reference proves the mechanism rather than assuming it: two rows
at seed 1234 agree and two unseeded rows do not.

The seed is **one-shot and shared**, which is two facts. `seed = Double.NaN` on the line after
the reseed means a second `noise` call *continues* the stream, so a three-slice noise stack has
slice 1 identical to the one-slice case's and slices 2 and 3 different from it and from each
other. And `rnd` is static, so a call from anywhere else moves it: the seed is a property of the
**session**, not of a call.

**`fillNoiseInt` is the exception and it is irreducible.** `NewImage.java:265-271` builds its own
`new Random()` rather than using the shared static, so no seed can reach it and two runs of the
same call differ. Those 21 rows carry `note=UNSEEDABLE`, every non-pixel column of them is
measured, and `create_int_image` refuses that fill by name — a fill nobody can diff cannot be
transcribed, and a plausible one would be worse than a refusal.

### `resetMinAndMax` twice over, and one of them is unobservable

`ShortProcessor.noise:1199` and `FloatProcessor.noise:755` both rescan; `ByteProcessor.noise`
does not, because a byte processor's range is a field initialiser with no scan behind it. Of the
two that do, only the **float** one survives: `createShortImage:305`'s `setMinAndMax(0, 65535)`
is unconditional, so a 16-bit noise fill reports 0..65535 and the scan is thrown away.
`createFloatImage:353`'s guard is what makes a 32-bit noise fill the **only** new image in ij1
whose display range comes from its own pixels — measured, `-2.0202746391296387/2.2163100242614746`
against `0/1` on every other 32-bit row.

## 5. `java.util.Random` had to be transcribed, and then so did `StrictMath.log`

The noise fills are a function of Java's generator, so
[`java_random.py`](../../src/pyfiji/ij1/java_random.py) reproduces the 48-bit LCG, `nextDouble`'s
two draws and `nextGaussian`'s polar method. `java.util.Random`'s arithmetic is **specified** in
its own javadoc, so a disagreement is a bug in the file rather than a difference of opinion —
which is a much better position than [`awt_image.py`](../../src/pyfiji/ij1/awt_image.py)'s
(ADR 0015).

**One term is not `Random`'s and it cost a second module.** `nextGaussian` ends in
`StrictMath.sqrt(-2 * StrictMath.log(s) / s)`. `sqrt` is required by IEEE 754 to be correctly
rounded, so Python's agrees by construction. `log` is not: `StrictMath`'s contract is fdlibm and
Python's `math.log` is the platform's libm. The reference dumps 12 gaussians for each of eleven
seeds as **raw bit patterns**, and against `math.log`:

> **128 of the 132 agreed and 4 did not** — seed 0's ninth and tenth, seed 42's first and
> second. Both disagreements are a **pair**, which is the tell: `nextGaussian` computes two
> values from one `multiplier`, so a wrong `log` moves both and a wrong `v1`/`v2` would move
> one. One was off by **2** ulps, so a one-ulp tolerance would not have covered it — and a
> tolerance is the wrong instrument anyway, because `ByteProcessor.noise` rounds the gaussian to
> an integer and a rounded value is either right or wrong.

So [`strict_math.py`](../../src/pyfiji/ij1/strict_math.py) transcribes fdlibm's own
`__ieee754_log`, which `StrictMath`'s contract *specifies* — following a specification rather
than modelling a library, which is the line [`CONTEXT.md`](../../CONTEXT.md)'s ninth caution
draws. All 132 patterns then agree. And the four failures were not a near miss: over 20,000
uniform doubles the two logs differ on about **7%** of them, which
`test_every_gaussian_bit_pattern_agrees_with_javas` asserts as a lower bound — if they ever
agree everywhere, the reason to keep the module has changed.

`setSeed` **clears the cached second gaussian**, which is the fact a transcription is most
likely to drop. Every row of the `random` group starts from a fresh reseed and so agrees either
way; the row that separates them is `door=setSeed clears the pair`.

## 6. Two stores of one flag, and they disagree on purpose

`ImageStack.getProcessor:320-323` reads a `signedInt` field to choose between an `IntProcessor`
and a `ColorProcessor` over the same packed `int[]`, and `NewImage.createStack:73-74` is the only
writer in the tree — under `type==RGB && signedInt`, reached **only for `slices>1`**.

So a single-plane signed-int image has an `IntProcessor` and a stack whose flag is **false**.
Measured: the `signedint` column is false on every `slices=1` row of the `signed` group and true
above it. PyFiji needs both bits for the same reason ij1 does — `uint32` cannot say which
reading of its bits is meant — so `ImagePlus.signed_int` says *the processor is an IntProcessor*
and `Stack.signed_int` says *`getProcessor` should build one*, and
`test_a_single_plane_signed_int_image_has_no_stack_flag` pins that they differ.

The one observable it decides today is the **palette**: `IntProcessor`'s constructor calls
`makeDefaultColorModel()` (`IntProcessor.java:20`), so a signed-int image carries the grey ramp
where a `ColorProcessor` carries a `DirectColorModel` and no palette at all.

`setOptions` itself is a **bare substring test** — `options.contains("32-bit int")` over the
whole string (`ImageStack.java:720`) — harmless only because one call site passes one literal.
The same shape as `FolderOpener`'s `contains("use")`, which is not harmless.

## 7. The dialog: two clamps three lines apart, and only one is safe

```java
if (staticType<GRAY8 || staticType>RGB) staticType = GRAY8;                   // :403-404
if (staticFillWith<OLD_FILL_WHITE||staticFillWith>FILL_NOISE)
    staticFillWith = FILL_WHITE;                                              // :405-406
…
gd.addChoice("Fill with:", fill, fill[staticFillWith]);                       // :410
```

`FILL_WHITE` is **4** and `fill` has **four** entries. So an out-of-range `new.fill` preference
is clamped to an index that throws `ArrayIndexOutOfBoundsException` at `:410` — before the
dialog is built — and the static is left at 4, so **every later open throws too** and
`savePreferences` would write 4 into the file. A guard that turns a bad preference into a
guaranteed exception. Measured at -1, 4, 5 and 9 in the dialog table's `fillclamp` group; the
type clamp three lines above is benign, because `GRAY8` is 0 and a legal index.

**Three answers to the same kind of bad input, in eight lines.** `slices<1` is clamped up to 1
(`:431`); `width<1` or `height<1` is an `IJ.error` and a `false` (`:432-434`); a fractional field
is **truncated** by `(int)gd.getNextNumber()`. So 0 slices is a one-plane image, 0 width is a
refusal, and 7.9 is 7. The error path returns *before* the write-back at `:436-441`, so a refused
width leaves the previous width in place.

**The type parse is not the inverse of the list it was built from** (`:419-426`):
`startsWith("8")`, `startsWith("16")`, `endsWith("RGB")||endsWith("rgb")`, else GRAY32. So
`"32-bit"` reaches GRAY32 through the **else** rather than by being recognised, and the lowercase
`rgb` arm cannot be produced by the dialog's own choice list at all — only by a macro options
string.

`getFill`'s zero remap is what makes the whole arrangement work: `OLD_FILL_WHITE` is 0 and
`openImage` passes the choice index raw, so indices 0..3 mean White, Black, Ramp, Noise only
because `getFill` maps 0 to `FILL_WHITE`. The 5/6/7 arm is transcribed and has no caller — no
door of ij1's produces those values.

### The five preference keys

`new.type`, `new.fill`, `new.width`, `new.height`, `new.slices` — the first group in
[`prefs.py`](../../src/pyfiji/ij1/prefs.py)'s registry where every member is `persisted`, read by
a **static field initialiser** (`NewImage.java:26-30`) and written by
`Prefs.java:520`'s `NewImage.savePreferences(prefs)`. Because they read at class-load, an edit to
`IJ_Prefs.txt` changes nothing until the JVM restarts, and `timing=CLASS_LOAD` is that fact.

`new.fill` holds the raw **choice index**, 0..3, and not a `FILL_*` constant. The default is
`FILL_BLACK`, which is 1 — the one value where the two vocabularies coincide, so the default
reads correctly under either reading and every other value does not.

## 8. What is refused, and it is three things

> **This section used to list five, and two were withdrawn** — `open()` and `IJ.newImage()`,
> both refused at `imp.show()`. Both refusals rested on claims about
> `WindowManager.checkForDuplicateName` and `macroRunning` that were **reasoned rather than
> read**, and reading the tree disproved both. See §10's fifth lesson; the mechanism turned out
> to be three lines against a subsystem, and both doors are now built.

* **`createIntImage`'s noise fill**, for the reason in §4.
* **The `label` arm of `IJ.createImage`'s seven-argument door.**
  `HyperStackMaker.labelHyperstack:102-120` fills each plane black and draws a 24 px `SansSerif`
  string into it — a font mechanism. The refusal does not hide anything, because those rows are
  measured: on a 5×3 image `yloc=30` exceeds the height, so ij1's own answer is an all-black
  plane with the text clipped away entirely and slice labels of the form `"1,2,1"` **with the
  quotes in them**.
* **`Commands`' Alt arm.** `Commands.java:19-20` sends the *same row* to
  `ij.plugin.HyperStackMaker` when Alt is held — one label, two commands, and nothing on screen
  says so. `IJ.alt_key_down()` is false for every PyFiji gesture, so the fork is unreachable
  from a click and the refusal is what makes that legible.

`createStack`'s `catch(OutOfMemoryError)` (`:114-117`) is a **declared divergence** rather than a
refusal: there is no JVM heap here, `IJ.max_memory` reports physical RAM and numpy raises
`MemoryError`, which is not an `Error` ij1 catches. What is transcribed is `ImageStack.trim`'s
rule, and it is arithmetic: `(int)Math.round(Math.log(nSlices)+1.0)` over the **natural** log, so
1000 slices lose 8 where a reader assuming log10 predicts 3, and a one- or two-slice stack is
emptied outright. Pinned over twelve counts in the `trim` group.

## 9. What the reference could not reach, said out loud

* **`wasCanceled()`.** `GenericDialog.show` calls `dispose()` under macro options
  (`:1509-1512`) and never sets the flag, so the macro door has no route to the cancel arm at
  `:415-416`. The dialog table carries a `NO INSTRUMENT` row saying so, and
  `test_a_cancelled_dialog_is_the_arm_the_reference_cannot_reach` drives it directly — the abort
  is what says #94's *getter with a side effect* was ported rather than the field beside it.
* **`createStack`'s out-of-memory arm.** The `oom` table reaches it at a **stated** heap and its
  own env file says so, because whether the `catch` is even entered depends on where the heap
  runs out: the handler's body allocates (`IJ.outOfMemory` builds a message and reaches
  `IJ.error`), and at `-Xmx64m` one row's error came out of **Nashorn's** class writer. Those
  rows are evidence about a heap, not about a rule.
* **`IJ.showProgress`'s seven calls inside `fillNoiseRGB`** (`:254-261`). Nothing reads a
  progress value back, so they are omitted rather than stubbed, and this sentence is the record.

## 10. Five things the instrument taught, now in `measuring.md`

* **`Macro.getOptions()` gates on the thread's *name*** (`Macro.java:86-95`) — it returns null
  unless the name starts with `Run$_` or `RMI TCP`. Under `jjs` the thread is `main`, so a
  `Macro.setOptions(…)` that looks like it worked leaves `GenericDialog` latching `macro=false`
  and `showDialog` opens a **real modal dialog on somebody's screen** and blocks until the
  process is killed. It happened once here. A precondition of driving *any* ij1 dialog from
  `jjs`, not a quirk of this one.
* **A failing memory request has to fail on both sides of the port.** Two drafts got the shape
  wrong in opposite directions. 20000×20000×40 **succeeded** for 8-bit, allocating 16 GB on the
  way, because the first plane is allocated before `createStack` runs. Then 10000×10000×1000 —
  93 GiB — overflowed ij1's 26.6 GB heap and **not** PyFiji's ceiling, which is physical RAM and
  128 GB on this desktop: same rule, different ceiling, opposite verdict, and the row would have
  read as a defect in the port. The survey now checks `IJ.max_memory()` against the request and
  prints `NO SPECIMEN` if a future machine's is larger.
* **A recipe column left out of the table becomes a wrong diff.** The groups pass four different
  titles and `title` was on the *reading* side only, so 34 rows disagreed about a value the
  harness had chosen. It is now both — recipe on the way in, reading on the way out — and the
  survey diffs it only where there was an image to ask.
* **A refusal's reason is a claim, and two of this ticket's were guesses.** `open()` and
  `IJ.newImage()` were refused at `imp.show()` on the grounds that
  `WindowManager.checkForDuplicateName` is *"a static nothing resets"* and that `IJ.newImage`'s
  `macroRunning` bracket *"suppresses"* the duplicate-name check. Neither survived
  `measuring.md` §2's own method. `WindowManager.java:325` **does** reset it, one line below the
  `if`; and grepping all of `ij/` for `macroRunning` finds two readers on that path, neither
  about names — a 500 ms wait when a locked image refuses a lock (`ImagePlus:207`) and the
  *save changes?* prompt on close (`ImageWindow:426`). §2 says *measure values, read rules*, and
  both of these were rules. What it cost was **coverage**: the mechanism was three lines and one
  already-measured grammar, not a subsystem, so a confident sentence kept two doors refused for
  no reason. A refusal with a plausible reason attached is the kind nobody re-examines, which
  makes a wrong reason more expensive here than an admitted *"unknown"* would have been.
  Every constraint that settled the shape at 1000×1000×1000000 — exceed both ceilings, keep plane
  1 inside a signed int — forces **a million one-megabyte allocations**, and each of them
  individually succeeds. So a build whose memory check does not fire never raises: it climbs a
  megabyte at a time until Windows dies, which it did twice here, the second time because a
  killed run had left the mutation live on disk and the next command inherited it. There is no
  safer shape (a single allocation that large cannot exist in Java at all), so the bound went into
  the harness: `_allocation_budget` caps any row at 64 MiB and answers `OVER BUDGET`, which is a
  loud disagreement rather than a quiet pass, and which covers `--compare` and the suite together
  because the tests drive rows through the survey's own driver.

## 11. The mutation pass, and what it bought

**106 mutants over four rounds, and the last two rounds were spent on the harness rather than on
the code.** The first scored 105 and **28 survived**; the triage widened the reference by two
groups, wrote nine tests, deleted one dead parameter and corrected three docstrings. Rounds two
and three then produced numbers that had to be **thrown away**, for two reasons worth more than
the numbers were, and round four re-scored all 31 from scratch: **26 killed, 5 survive** — plus 12 more on the show path the withdrawn refusals opened up, of which 11 died. Read as
[#85](https://github.com/aseeber/PyFiji/issues/85)'s caution says to — *a surviving mutant is a
claim about the specimens first and about the code second* — most of the 28 were the reference's
fault rather than the transcription's.

### Why two rounds were void, and both faults were the harness

* **A flaky oracle.** `test_the_memory_check_reads_both_the_flag_and_the_ceiling` drove the strict
  bound with `max_memory = lambda: current_memory() + wanted`, which is not a ceiling but a race:
  `_enough_memory` re-reads `current_memory()` after its `gc`, the resident set has moved, and
  `available` lands under `wanted`. It failed on **roughly half of all runs with no mutation
  applied**. The cost was not a red suite — it was evidence. Two mutants this doc had named as
  expected survivors came back `killed` in two seconds each, so the pass appeared to have found
  tests where it had found noise, and every *kill* in those rounds became unusable. Round four,
  with both readings stubbed, restored both to the residue exactly as claimed. `CONTEXT.md`'s
  sixty-fifth caution.
* **A mutant that took the desktop down, twice.** `the memory check never runs` disarms the
  `CHECK_AVAILABLE_MEMORY` guard, and §7's failing shape is 931 GiB *as a million one-megabyte
  slices* — each of which succeeds, so nothing raises and the loop simply consumes the machine.
  Once from `pytest`, once from `--compare`, the second time because a killed run had left the
  mutation live in `src/`. The specimen cannot be made safe (see §10), so the bound went into the
  harness: `_allocation_budget` caps any row at 64 MiB and answers `OVER BUDGET`. The mutant now
  dies in 1.6 s. `CONTEXT.md`'s sixty-fourth caution.

Both are the same shape of mistake — **the instrument was wrong and the readings looked like
findings** — which is why they are written up here at the same length as the code findings.

And because those two rounds had to be discarded on the strength of a log file nobody else can
read, round four's verdicts are written out below rather than cited. A mutation pass whose
evidence lives only in `build/` is a claim, not a measurement — the same standard this doc holds
the reference tables to.

**Two whole reference groups exist because of it**, and neither would have been thought of
otherwise:

* **`strictlog`, 35 rows — and 11 of them took three separate searches.** Mutants on fdlibm's
  sqrt(2)/2 split constant, on its `|f| < 2**-20` short series and on its `i>0`/`i<=0` grouping
  all survived the 132 gaussian patterns, because `s = v1² + v2²` for uniform `v1`, `v2` never
  lands in those arms. Directed inputs — given as **raw bit patterns**, three straddling the
  mantissa where `hx + 0x95F64` crosses `0x100000`, six within 2⁻²⁰ of 1.0, six at the ends of the
  interval test, two subnormals — reach all three arms, **and reaching them killed nothing**: at
  every one of those 24 inputs the mutated and original paths agreed to the last bit. Each of the
  three then needed its own hunt, and each taught the same lesson differently:

  | mutation | what the tidy inputs missed | how the separating input was found |
  |---|---|---|
  | split constant **down** (`0x95F63`) | the boundary mantissa alone is not enough | it also needs a **low word of all ones** — `0x3ff6a09cffffffff` |
  | split constant **up** (`0x95F65`) | a boundary has **two sides**, and the first hunt covered one | mantissa `0x6a09b` with a *small* low word; two rows, because the last bit falls each way |
  | `i>0`/`i<=0` grouping | all five `fork` rows sit **on** the boundary | sample the **interior**: the two groupings disagree on 708 of 16,324 doubles — 4%, and none of them near the edge |

  The third is the sharpest of the three. Two algebraically-equal groupings are *closest* on the
  branch boundary, so for a **rounding** difference the boundary is the least informative input
  there is — which is the exact opposite of where a boundary test looks. So: reaching a branch is
  not separating it, a boundary has two sides, and if the difference is one of rounding rather
  than of value, look away from the boundary.

  Each row also carries `Math.log`'s answer beside `StrictMath`'s, because the JLS lets those two
  differ and a row where they do is the measurement that says which one a transcription must
  follow. Three of the eleven searched rows are such rows.
* **`bpnoise`, 21 rows.** `fillNoiseByte` offsets a zeroed plane to 127 and draws at sd 31, which
  is four sigma from either end — so `v>=0 && v<=255` almost never rejects, and mutants that
  clamped instead of redrawing or made the bound exclusive both survived 420 rows. Driving
  `ByteProcessor.noise` directly on planes pre-filled to 255, 0 and 128 at sd 90, 200 and 1
  reaches both bounds; **255 at sd 1** is the one that separates `<=255` from `<255`, because a
  draw of exactly 0 is then common.

**One dead parameter went.** `short_processor.add` took a `signed_16_bit` flag and set ij1's
`offset` from it, argued for on the grounds that the cancellation is a property of ADD rather
than of `process`. A mutant that set the offset unconditionally survived, which is
[CONTEXT.md](../../CONTEXT.md)'s fortieth caution from the other side: a condition PyFiji adds
needs the same justification as a divergence, and one no input can distinguish has none.

**And three docstrings were wrong.** The RGB ramp's said *"drop any one mask and the sign bits
smear into the neighbouring channel"*. Two mutants disproved it: the **red** mask is redundant
because the bits it would let through are 24-31, which the `0xff000000` in front has already
set — and the `(byte)` cast is redundant *given* the masks, because without it the values are
already 0..255. So of four lines two are load-bearing (green and blue) and two are redundant in
the original, and which is which is decided by a constant in a different expression. Neither is
tested individually, because a test that pinned the red mask would pass, name the wrong cause and
survive the mutation that matters (#68's rule).

### Round four's verdicts, in full, because the harness is not committed

`build/` is git-ignored — it is the scratch area, and no ticket has committed a mutation
harness — so a log file is not evidence anybody else can check. The 31 names below are, and each
one describes its own mutation well enough to re-apply by hand. **26 killed, 5 survived.**

| verdict | mutants |
|---|---|
| killed (26) | `getSize` errors with a title · the float ramp divides in float32 · the memory check runs whatever the options say · the memory check never runs · a zero ceiling refuses rather than skipping · the memory bound is `>=` rather than `>` · the write-back happens under a macro too · `CHECK_AVAILABLE_MEMORY` is not added · `isMacro` becomes a fresh predicate · the rejection loop accepts `s == 0` · …accepts `s == 1` · the sqrt(2)/2 split constant moves (both directions) · the `\|f\| < 2**-20` short series is dropped · the `i>0`/`i<=0` groupings are swapped · byte noise clamps instead of redrawing · byte noise's bound is exclusive · `setChannel`'s reset mask keeps the old byte · `setChannel`'s channel-4 shift is 32 · the seed is not narrowed to an int · `invertLut` loses the range it carried · `setOptions` matches a shorter substring · `setOptions` ignores `None` by setting `False` · `deleteLastSlice` raises on an empty stack · the short add drops its clamp · `ImageStack.create` stops overwriting the 16/32 sentinel range |
| survived (5) | the five in the residue table below |

Three of those kills are new since round one and each cost a reference row rather than a test:
both directions of the split constant, and the grouping swap. Two more — `if (stack.size()>1)`
and the `add`/`noise` order — were reported killed by the void rounds and are **not** in the list
above, because round four put them back where they belong.

### A twelfth mutant on the show path, and the one that survived is the correction itself

Withdrawing the two refusals (§10's fifth lesson) added a branch, so it got its own pass: **12
mutants, 11 killed.** The survivor is the mistake the correction was about — move
`checkForDuplicateName`'s reset *inside* the `if`, which is what *"a static nothing resets"*
would have meant — and it survives for a reason worth having found: the two placements are
**observationally identical**, because clearing a false flag does nothing. So the correction
stands (the reset exists, which is what the refusal denied) while the emphasis on *where* it sits
does not, and the docstring now says so instead of claiming a mechanism.

The mutant that separates the real rule from the redundant detail is the reset moved inside the
**inner** `if` — reset only when a rename actually happened — and that one is **killed**, by the
assertion that an armed add of a *non*-colliding title still spends the flag. One line, two
mutations, and only one of them is about anything.

### The residue: six survivors, each with the input that would kill it

Round four confirmed this table unchanged, and two of its rows are the reason the flake mattered:
rounds two and three reported `if (stack.size()>1)` and the `add`/`noise` order as **killed**,
which would have meant a test had started asserting a line that does nothing — #68's failure. They
were the race. The list below is what four rounds actually leave standing.

| what survives | why no input here reaches it |
|---|---|
| the RGB ramp's **red mask** | redundant given the alpha — see above |
| the RGB ramp's **`(byte)` cast** | redundant given the masks |
| `createStack`'s `if (stack.size()>1)` | the loop appends before it checks the escape, so the list always holds ≥ 2; the other arm needs a stack `trim()` has cut down, which is the `OutOfMemoryError` path PyFiji does not have |
| the noise **size threshold** (10 against 250) | it gates `IJ.showStatus`/`showProgress` only, and neither has an observable in this reference |
| the three `add`s before the three `noise`s | `add` draws nothing, so interleaving them changes no answer — the *noise* order is what matters and is asserted |
| `checkForDuplicateName`'s reset being **outside** the `if` (`:325`) | clearing a flag that is already false is a no-op, so the two placements differ on no input. Found by the show path's own pass, below |

All six are named at their lines rather than tested, which is the resolution
[#68](https://github.com/aseeber/PyFiji/issues/68) and [#71](https://github.com/aseeber/PyFiji/issues/71)
arrived at from opposite directions: transcribe the redundant line because ij1 wrote it, say in
the docstring that it is redundant, and do **not** write a test that asserts it.

## 12. Where this leaves the smFRET port

All three call sites are `IJ.createImage(title, "16-bit black", w, h, 1)`, and what they get is
zeros at a display range of **0..65535** — from `:305`'s unconditional `setMinAndMax`, not from a
scan — with no stack, because `slices=1` skips `createStack` and therefore skips the null
dereference of §3 as well. The plugin's own comment says the 16-bit is deliberate: a 16-bit image
survives TurboReg's float32 round trip without being auto-scaled where an 8-bit one does not.

Whether the port uses this row or diverts to a Python library is still
[#83](https://github.com/aseeber/PyFiji/issues/83)'s decision, not this ticket's.
