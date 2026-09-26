# Two invariant rows cost a 662-line transform, and the row that paid for it is the only one whose cell contains a pixel

[#352](https://github.com/aseeber/PyFiji/issues/352), `Process ▸ FFT @ invariant`. The code is
`src/pyfiji/ij1/fht.py`, `fft_math.py`, `fft_custom_filter.py` and `fft_filter.py`, with
corrections in `fft.py`, `image_processor.py` and `window_manager.py`; the assertions are
`tests/test_fft_invariant_rows.py` and the three tests of `tests/test_fft.py` this ticket
rewrote.

The ticket's two rows are `Custom Filter...` (`ij.plugin.filter.FFTCustomFilter`) and
`FD Math...` (`ij.plugin.FFTMath`). The submenu's third invariant row, `FFT Options...`, is
`ij.plugin.FFT`'s and stays in the mechanism queue; `Bandpass Filter...` is
[#414](https://github.com/aseeber/PyFiji/issues/414)'s and `Make Circular Selection...` is
[#355](https://github.com/aseeber/PyFiji/issues/355)'s — **discharged**, as a
`NeedsMechanism` row on `GenericDialog.addSlider`, with everything on either side of the
refused statement measured: `docs/wayfinder/circular-roi-maker-rows.md`. A third row that is
nobody's ticket,
`Process ▸ FFT ▸ FFT`, was built here as well — §6 is the argument for that.

---

## 1. Neither owned row's measured cell contains a pixel either class wrote, and they stop for opposite reasons

`docs/wayfinder/command-effects.tsv:321-322`, both specimens:

| row | specimen a (8-bit 64×64×17) | specimen b (16-bit 96×64×16) |
| --- | --- | --- |
| `Custom Filter...` | `THREW`, `log=FFT: The filter cannot be the same as the image being filtered.` | identical |
| `FD Math...` | `OK`, a 16×16 32-bit `Result`, `img.px=8a0d2bb0`, `img.dmin=img.dmax=1` | identical |

Both rows are `invariant` and the two reasons are different in kind.

**`Custom Filter...` stops on a static.** `filterIndex` is `private static int filterIndex = 1`
(`FFTCustomFilter.java:16`) and `getFilter:134` builds its choice from
`WindowManager.getIDList()`, which is window order. The harness opens `second` and then the
specimen and makes the specimen frontmost, so the list is `[second, s.tif]` and index 1 *is*
the image being filtered — `:158`'s `filterImp==imp` fires on the first click of a fresh
session. Nothing on that path reads a pixel, a size or a bit depth, so the 8-bit and the
16-bit arms cannot disagree.

**`FD Math...` stops on a size filter, which is the interesting half.** `showDialog:34-40`
strikes out every open image that is not square with a power-of-two width. On specimen a both
windows survive — `second` is a blank 16×16 and `s.tif` is 64×64 — and on b only `second`
does, because `s.tif` is 96×64. `index1` and `index2` are statics starting at **0**, so index
0 is `second` on both arms and the row correlates a blank image with itself either way. **The
tier is produced by a filter, not by the row ignoring its input**: give the same click a
square specimen at index 0 and the two arms part immediately.

### The `obs_` columns are not identical and that is the precise statement of "invariant"

`after_a` and `after_b` are byte-identical for both rows; `obs_a` and `obs_b` are not, because
`obs_` is the *delta* from a precondition the two specimens do not share. What is identical is
every term to the right of a `>`. `tests/test_fft_invariant_rows.py` §1 splits on the arrow
and compares only those halves, which is what the tier claim actually asserts and is a
stronger statement than comparing `after_` alone.

---

## 2. `FD Math...`' one measured number is a test of `Float.MIN_VALUE`'s sign

`8a0d2bb0` is the SHA-256 prefix of 256 big-endian `1.0f`. The digest of the same 1024 bytes
all zero is `5f70bf18`, and a reader who worked the row out from the class would predict the
second: `second` is blank, so its transform is zero, so the conjugate product is zero, so the
power spectrum is zero.

Two things intervene, and both are in `FHT.getPowerSpectrum` (`FHT.java:401-446`).

**The macro fork answers *Do inverse transform* false.** `doInverse` is a static initialised
`true` (`FFTMath.java:18`) and the dialog's fifth widget is an `addCheckbox`. Under
`Macro.getOptions()` every `getNextBoolean` reads false unless the options string names the
label (`GenericDialog.java:1347-1350`), and the reference's arm passes one that names nothing
— `docs/wayfinder/the-macro-fork.md`. So the click takes `:144-150`: `getPowerSpectrum()`,
`convertToFloat()`, and the `FHT` itself hung on the image as a property. Not `:136-143`'s
inverse transform.

**And the log scaling degenerates upward.** `:406-407` seeds the search with

```java
float min = Float.MAX_VALUE;
float max = Float.MIN_VALUE;
```

and `Float.MIN_VALUE` is the smallest *positive* float, 1.4E-45 — not the most negative one.
On an all-zero spectrum `min` becomes 0 and `max` stays at that seed, so:

| step | value |
| --- | --- |
| `max = log(1.4E-45)` | −103.28 |
| `min = log(0)` | −Infinity |
| `max-min > 50` | +Infinity > 50, so `min = max - 50` = −153.28 |
| `scale = 253.999/(max-min)` | 5.07998 |
| `r = (log(0) - min) * scale` | −Infinity |
| `isNaN(r) \|\| r<0` | **the second disjunct**, so `r = 0` |
| `ps[i] = (byte)(r+1f)` | **1** |

Four separate details each turn that 1 into a 0 if read wrong: the seed's sign, the `>50`
guard, the `r<0` disjunct beside the `isNaN` one, and the `+1f` floor. The cell grades all
four and nothing else about the transform, which is why §3 and §4 exist.

### The property count is 1 and its digest is that of the four characters `FHT`, `=`, `null`

`FFTMath:149` puts the `FHT` **object** into the property map. `command_effects.js:1763-1773`
reads properties back with `java.util.Properties.getProperty`, which returns null for a value
that is not a `String`, so the cell's `1:cfb33168` is the digest of `FHT=null\n`. Recomputed
in the test rather than quoted, so the reading is checkable rather than asserted.

---

**Read a second time, with no engine present, and it came out the same.** This ticket's
first attempt ended without a sentinel while its ratchets were still running; the campaign's
next iteration claimed #352, found this branch already staged in another session's worktree,
and released the ticket rather than race it -- leaving
[one finding on the issue](https://github.com/aseeber/PyFiji/issues/352#issuecomment-5710917919):
that this cell *cannot tell a correct Fast Hartley Transform from a broken one*, because six of
its terms rebuild from the class's guards and the harness's zero operands alone -- `8a0d2bb0` as
256 big-endian `1.0f`, `5f70bf18` as what the inverse arm would give, `cfb33168` as
`dstr("FHT=null
")`, `35b210c7` as `dstr("|null")`. That is this section's reading, reached
independently, and it is why the cell is oracle 1 of §3's four rather than the only one: an
engine graded against this cell alone would be graded against nothing.

## 3. The transform is graded three more ways, and one of them does not read the Java at all

`ij.process.FHT` is 662 lines and no committed reference held its output when this ticket
started. Four oracles now stand under it, in ascending order of independence from this
reading of the Java:

1. **The two rows' own cells** — §1 and §2. They grade the guards and the log scaling.
2. **A second implementation.** `tests/test_fft_invariant_rows.py`'s `_dfht3_scalar` is ij1's
   three nested loops (`FHT.java:278-350`) written out element by element, sharing no
   expression with the shipped batched form, and the two are compared with `array_equal` —
   not `approx` — over every power-of-two length from 4 to 256 and both directions. They are
   the same operations on the same float32 values in the same order, so exact agreement is
   the only acceptable answer.
3. **numpy's FFT, through the Hartley identity `H = Re(F) − Im(F)`.** True of the *definition*
   rather than of ij1's factorisation, so it would still stand if every line of the Java had
   been misread in the same way. Asserted for the 1-D transform, the corrected 2-D one, the
   complex transform's two slices, and `getRawPowerSpectrum` against `|F|²`.
4. **A measured pixel**, which is §6.

### Why the shipped `dfht3` is not ij1's loop nest

Transcribed literally, `rc2DFHT` is `maxN²·log₂ maxN` Python iterations — about 4.6 million
for a 512×512 transform, which is minutes. The butterflies of one stage are disjoint across
groups *and* across rows, so one `reshape` turns `gpNum` and the row index into array axes and
only `bfNum` stays a loop: about `maxN` vector operations per two-dimensional pass. That is a
second algorithm until something proves it is not, which is `binary_processor`'s ruling and
the reason oracle 2 exists in the form it does.

### The correction loop is what makes it a 2-D Hartley transform rather than a separable one

`rc2DFHT`'s first four steps give the separable transform — a 1-D Hartley down the rows and
then down the columns — which is **not** the two-dimensional Hartley transform.
`FHT.java:247-261` is Bracewell's correction, folding each `(row, col)` against its three
mirror partners. The test asserts both halves: the shipped transform matches `Re(F) − Im(F)`
of numpy's 2-D FFT, and the separable transform computed from numpy alone **does not** — so
dropping the correction fails the test rather than passing it on a tolerance.

The correction's quadruples partition the image, which is what makes vectorising it exact:
`row` and `col` each run `0..maxN/2` inclusive and each unordered quadruple
`{(r,c),(N−r,c),(r,N−c),(N−r,N−c)}` is reached exactly once. The degenerate cases — `row` or
`col` equal to 0 or `maxN/2`, where a partner is the cell itself — are not special-cased in
ij1 and need none: `E` comes out 0 there and all four writes store what they read.

### What no oracle here can settle

`makeSinCosTables` accumulates `theta += dTheta` in `double` and narrows each `Math.cos` to
`float`. Java's `Math.cos` and Python's `math.cos` are each allowed to be a ulp out and are
not required to agree, so a table entry can differ in the last double bit before the
narrowing. After the cast that difference vanishes for every angle tested here, and §6's
measured digests agree byte for byte on two specimens — but no run of ij1's own
`makeSinCosTables` was taken. §7 spells the command.

---

## 4. `divide` drops the halves `multiply` keeps, and that asymmetry is not a bug

`FHT.multiply` (`:580-601`) splits the second transform into its even and odd parts with a
`/2` on each; `FHT.divide` (`:607-629`) writes the same two expressions **without** it,
because `mag` is `|H2|²` without the same factor and the halves cancel. A transcription that
"fixed" the asymmetry would halve every deconvolution.

The test proves the cancellation survived by a property rather than by re-reading: dividing a
product by one of its factors returns the other, which a spurious `/2` on either side would
scale by 2 or by ½.

**The arithmetic widens and the transcription has to widen with it.** `h2e` and `h2o` are
declared `double` and computed entirely in `float` — `float+float` then `float/2` — so they
are exact float values held in a double. The products `h1[..]*h2e` are then `float*double`,
evaluated in `double`, and only the final assignment narrows. So the sum of two products
rounds **once**; a float32 expression would round twice and disagree in the last bit.

---

## 5. `Custom Filter...` runs, and the one arm of it that refuses is an image shape

The measured cell stops in `setup`, but the row is built and its whole path runs: pad and
mirror to a square of at least 1.5× the longest side, forward transform, multiply by the
filter with the quadrants swapped into place, inverse transform, crop back, insert. Graded on
properties, because no cell reaches it: an 8-bit filter of 255 everywhere is the identity, and
a centred disc reduces the standard deviation of white noise. Dropping the inverse transform
breaks the first; dropping `customFilter`'s quadrant swap breaks the second.

**The 24-bit arm refuses by name.** `newFHT:98-102` and `doInverseTransform:75-80` are
`ColorProcessor.getBrightness`/`setBrightness`, a pair `ij1/color_processor.py` does not have.
That is a refusal *inside* a built row — `animator._hyperstack_fog`'s position and
`executer.is_built`'s rule — and `ij1/fft.py` refuses on the same pair from the other end of
the submenu.

### `tileMirror` needed two flips, and neither had a home

`FFTFilter.tileMirror` (`FFTFilter.java:159-211`) is the padding, and it calls
`flipHorizontal`/`flipVertical` five times between four tiling loops. Neither existed in
`ij1/image_processor.py`, and reading the four `flipVertical` overrides for the transcription
turned up two things worth recording.

**`flipVertical` is abstract in `ImageProcessor` and written out four times, identically
except for the declared type of the temporary** (`byte`, `short`, `float`, `int`). One
function here, and the test compares the four Java bodies to each other with the type name
stripped, so a future ij1 that changed one would fail rather than diverge quietly.

**`flipHorizontal` is one concrete method and it moves every pixel through an `int`**
(`ImageProcessor.java:1659-1668`, via `getColumn`/`putColumn`). For byte, short and RGB that
detour is exactly lossless. For float it is not: `FloatProcessor.getPixel` is
`Float.floatToIntBits`, which **collapses every NaN to the canonical `0x7fc00000`** — so
flipping a 32-bit image horizontally rewrites a negative NaN and flipping it vertically does
not, and only on the columns actually swapped. An odd-width image's middle column keeps its
NaN, which is what makes the difference observable rather than theoretical. Reproduced, not
smoothed over.

`ij1/fft_filter.py` holds `tileMirror` **and nothing else**. `Bandpass Filter...` is #414's
row and a module with no `MENU_ROWS` and no `MENU_GAPS` registers nothing
(`executer._register_module`), so that row's `NotBuilt` classification is untouched by this
file existing.

---

## 6. Paying the mechanism did not turn its row green; transcribing forty lines did, in the same commit

`Process ▸ FFT ▸ FFT` was `fft.MENU_GAPS`' first entry from
[#324](https://github.com/aseeber/PyFiji/issues/324), naming `ij.process.FHT`. That entry's
own comment in `command_survey.MECHANISM_NAMES` said out loud that landing the engine would
**not** turn the row green, and named the reason: `pad:348` reads
`ImageStatistics.getStatistics(ip, MEAN, null)` and `doForwardTransform:289` reads
`ps.getStats().mean`, so `ij.process.ImageStatistics` gated the row from behind the transform.
It was deliberately kept out of the vocabulary, because *a name with no row refusing on it
first is dead vocabulary*.

**The prediction held. Its stated cause did not.** #327 and #329 built
`ij1/image_statistics.py` in between, and `get_statistics` fills the mean whatever the option
word asks for. So when #352 transcribed the transform, the arm had **no absent mechanism left
at all** — only untranscribed lines. The row did not turn green on its own; it was built, in
the same commit, out of `pad`, `doForwardTransform`, `setImageProperties` and
`enhanceContrast`.

That is the shape [#319](https://github.com/aseeber/PyFiji/issues/319) found one level down —
a census claiming a shortfall that had been built — and the general lesson is about a
**sentence naming two absences**. A refusal that names a second gap behind the first is right
to say so and cannot be graded on it: `MECHANISM_NAMES` keys off the first name, so the second
one goes stale silently, because nothing refuses on it and therefore nothing checks it. The
first name's own staleness would have been caught the moment the row ran; the second's was
caught only because somebody read the sentence.

### Why building that row belonged in this ticket

Three reasons, and the first alone would not have been enough.

1. **The refusal had to change either way.** Leaving `MENU_GAPS["FFT"]` naming a transform
   this commit shipped would be a false sentence on a menu row — the thing this repository's
   whole method is against.
2. **The mechanism queue's standing promise is that a queued row turns green the day its
   mechanism lands**, and [#406](https://github.com/aseeber/PyFiji/issues/406) is the
   precedent for a ticket landing a mechanism and freeing the row queued behind it.
3. **It is the only committed measurement of this transform's output anywhere in the
   repository.** `command-effects.tsv:316` carries `img.px=132896f8` for a 16×16 8-bit
   `FFT of s.tif` on specimen a and `76962490` on b — two power spectra a *running Fiji*
   produced, from an 8-bit and a 16-bit specimen, both cropped to the same 16×16 selection.
   Reproduced here byte for byte. That is the purpose-built reference #324 said the engine
   would owe, arriving as a cell somebody had already recorded, and no amount of numpy
   agreement is worth as much.

The vocabulary and the reach table moved with it: `MECHANISM_NAMES` 35 → 34, and
`mechanism_reach.SITES` lost the same key, which forced `docs/wayfinder/mechanism-reach.tsv`'s
**first subtraction** — six rows out, none changed, 35 mechanisms to 34. That the delta is
exactly six rows is itself #406's reading restated: the walk is over `build/ij1src/` and a
Python module landing cannot move a single edge of it.

### What that leaves reachable and unbuilt

`FFT` now writes an `FHT` onto the window it opens, which is the one writer ij1 has
(`:290`) — so `fft.FFT.run`'s `instanceof` test at `:88` stopped being vacuous, and three arms
that were unreachable became reachable and still refuse. Each names what it waits on:

* `doInverseTransform` → `FFT.doMasking` (`:246-296`), the painted-mask filter.
* `doFHTInverseTransform` → `FFT.unpad` (`:559-570`), which needs `ImagePlus.getNumericProp`
  and `crop("stack")`.
* `doComplexInverseTransform` → the same `unpad`, plus `c2c2DFFT`/`cplxFHT`.

So a user can now take a forward transform and cannot take it back. That is a real seam and it
is named rather than hidden; it belongs to whoever next picks up `ij.plugin.FFT`.

---

## 7. What is still owed

**A purpose-built `jjs` run over `FHT` itself, and this ticket did not take one.** It needs
neither the `fiji-session` nor the `desktop` lock — `jjs -cp ij-1.54p.jar` is the door
`tools/rank_filters_reference.js` and thirty other instruments use — and the unattended
session that resolved #352 is **denied out-of-tree execution at the permission layer**, so
this is a boundary and not a judgement. The command:

```
jjs -cp C:\Utility\Fiji.app\jars\ij-1.54p.jar tools/<new>_reference.js -- <out.tsv>
```

What it would settle that nothing here can: whether `makeSinCosTables`' table agrees with
ij1's entry for entry, rather than agreeing after an 8-bit log scaling has quantised the
difference away. §6's two digests are strong evidence that it does — two specimens, two pixel
types, byte-identical — and they are not the same claim.

**`FFT`'s three reachable refusals**, listed at the end of §6. None is this ticket's.

**`FFTFilter`'s other methods**, named in `ij1/fft_filter.py`'s `NOT_TRANSCRIBED_HERE`.
#414's — and that tuple turned out to be wrong in three of its six names, which is
[`fft-filter-rows.md`](fft-filter-rows.md) §8. The class declares **seven** methods, six of
them were left here, and the list that said so named `showDialog`, `setSignedDouble` and
`makeFilter`, none of which this class has. Discharged by #414, which transcribed the class
whole and replaced the tuple with a `getDeclaredMethods()` group in its own reference.

The paragraph above it is the one that got the better news: **#414's `filter` group is the
out-of-tree run this section asks for.** 208 rows of forward transform, filter and inverse
transform, digested byte for byte against ij1 under `jjs -cp ij-1.54p.jar`, and they agree —
so `makeSinCosTables`' tables are now graded by something other than an 8-bit log scaling.

**Three methods of `FHT` transcribed for nobody, and only two of them are uncalled.**
`calculateAmplitude` and `changeValues` have no call site anywhere in the pinned tree —
`FFT.changeValuesAndSymmetrize` and `ij/macro/Functions.java`'s own `changeValues` are
different methods that share a prefix. `fourier1D` has **one**: `Functions.java:6226`'s
`new FHT().fourier1D(data, windowType)`, the macro language's `Array.fourier`, reachable only
through `ij.macro.Interpreter` — which is itself a mechanism-queue entry. So none of the three
is reachable from a menu row today, and one of them is reachable from something else that is
also absent. All three are transcribed as public API and graded by the tests, so whoever finds
a caller inherits a transcription rather than a gap.
