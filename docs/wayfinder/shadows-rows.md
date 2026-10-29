# `Process ▸ Shadows`, all nine rows

[#433](https://github.com/aseeber/PyFiji/issues/433) — nine rows, one class, ninety-nine
lines of ij1, and **one method the port did not have**.

| row | tier | arg | measured arm | answer |
| --- | --- | --- | --- | --- |
| `North` | specimen-dependent | `north` | `convolve3x3({1,2,1,0,1,0,-1,-2,-1})` | **runs** |
| `Northeast` | specimen-dependent | `northeast` | `convolve3x3({0,1,2,-1,1,1,-2,-1,0})` | **runs** |
| `East` | specimen-dependent | `east` | `convolve3x3({-1,0,1,-2,1,2,-1,0,1})` | **runs** |
| `Southeast` | specimen-dependent | `southeast` | `convolve3x3({-2,-1,0,-1,1,1,0,1,2})` | **runs** |
| `South` | specimen-dependent | `south` | `convolve3x3({-1,-2,-1,0,1,0,1,2,1})` | **runs** |
| `Southwest` | specimen-dependent | `southwest` | `convolve3x3({0,-1,-2,1,1,-1,2,1,0})` | **runs** |
| `West` | specimen-dependent | `west` | `convolve3x3({1,0,-1,2,1,-2,1,0,-1})` | **runs** |
| `Northwest` | specimen-dependent | `northwest` | `convolve3x3({2,1,0,1,1,-1,0,-1,-2})` | **runs** |
| `Shadows Demo` | invariant | `demo` | `IJ.error` at `setup:17` | **runs**, by reproducing the refusal |

The module is [`src/pyfiji/ij1/shadows.py`](../../src/pyfiji/ij1/shadows.py) and the tests
are [`tests/test_shadows.py`](../../tests/test_shadows.py). The reference is
`shadows-reference.tsv` — 289 rows measured under `jjs` with no Fiji running, by
`tools/shadows_reference.js`, and diffed by `tools/shadows_survey.py --compare`.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle
in the *neither* bucket, which is where `docs/agents/measuring.md` §3 says a question about
`ij/process` and `ij/plugin/filter` belongs.

## 1. Nine rows, eight kernels, and one call

`Shadows.java:60-98` is eight public methods of two statements each:

```java
public void north(ImageProcessor ip) {
    int[] kernel = {1,2,1, 0,1,0,  -1,-2,-1};
    ip.convolve3x3(kernel);
}
```

and `run` (`:42-49`) is eight `else if`s that pick one. So the eight specimen-dependent rows
of this submenu are, between them, **eight nine-integer literals** — and the whole of what
they needed was `ImageProcessor.convolve3x3`, which is abstract at `ImageProcessor.java:2259`
and had no PyFiji equivalent at all.

That is why this was a class ticket rather than two submenu ones. ADR 0014's spanning clause
lifts a class whose rows cross a backlog group into a unit of its own, and these nine cross
one: eight at `specimen-dependent` and `Shadows Demo` at `invariant`, in one submenu. Split
by tier, the second ticket would have had nothing left to do.

**`run` has no `else`.** A misspelled argument runs, touches nothing, and reports success —
`shadows-reference.tsv`'s three `setup/notadirection` rows return the same flags as every
real one, because `setup` never looks at `arg` except to compare it with `"demo"`.

## 2. Every one of the eight kernels sums to 1, so the divide is dead on every row here

`convolve3x3`'s byte arm is:

```java
int scale = 0;
for (int i=0; i<kernel.length; i++) scale += kernel[i];   ByteProcessor.java:522-523
if (scale==0) scale = 1;                                  :524
...
sum = (sum+scale/2)/scale;   //add scale/2 to round       :551
```

Add up any row of the table at the top and you get 1. With `scale == 1`, `scale/2` is 0 and
the division is by one — so **the `scale==0` guard, the rounding term and Java's
truncate-toward-zero division are all unreachable from this submenu**, and a transcription
graded only against these nine rows would be free to get every one of them wrong.

That is the finding that decided how the reference had to be built.
`tools/shadows_reference.js`'s `kernels` group drives the same public door with five kernels
no menu row carries, and `tests/test_shadows.py` runs the breach as an experiment — drop the
rounding term, count the cells that move:

| kernel | sum | rows that move | why |
| --- | --- | --- | --- |
| `mean9` | 9 | 6 of 9 | `scale/2` is 4; every remainder above half changes |
| `big` | 270 | 6 of 9 | the three that hold saturate at the ceiling either way |
| `neg4` | -4 | 3 of 9 | `scale/2` is **-2**, so the term points the wrong way |
| `zero` | 0 | 0 of 9 | `if (scale==0) scale = 1` fires; here for that guard |
| `negsum` | -1 | 0 of 9 | `scale/2` truncates to 0; here for the quotient's *sign* |

Fifteen of the sixty-five, and **nought of the hundred and ninety-two** rows the menu can
produce. Three of the five extra kernels reach the rounding term and two do not, which is
why five were needed rather than one.

`neg4` is the row a reimplementation gets wrong with the reference in front of it: Java's
`/` rounds toward zero (JLS §15.17.2), so `-4/2` is `-2` where Python's `//` gives `-2` and
`-1/2` is `0` where Python gives `-1`. `float_processor.java_int_div` is that, beside
`java_int_sum` because this file is already where Java's integer semantics live for this
tree.

## 3. Four overrides, three arithmetics, and two of them write different pixels

| class | line | the sum | the divide | the clamp | what it writes |
| --- | --- | --- | --- | --- | --- |
| `ByteProcessor` | `:514-557` | `int` | `(sum+scale/2)/scale` | 0..255 | the roi |
| `ShortProcessor` | `:643-645`, `:716-732` | `int` | `(sum+scale/2)/scale` | 0..65535 | the roi |
| `FloatProcessor` | `:570-572`, `:643-657` | `float` | `sum * (1f/scale)` | none | the roi |
| `ColorProcessor` | `:1105-1189` | `int`, per channel | `sum/scale` | 0..255 | the **interior** |

Three of these are line-for-line the same method with one width changed. The fourth is not,
and both of its differences are visible on any RGB image:

* **`rsum /= scale` has no rounding term** (`:1151`, `:1164`, `:1177`). The same kernel over
  the same grey values gives a different answer through an RGB image than through an 8-bit
  one — measured in the smallest form there is: a 5x5 of zeros with a single **5** in the
  middle, under `mean9`, is nine 1s through the byte arm and nine 0s through the RGB arm.
* **It loops `yMin..yMax` and `xMin..xMax`** (`:1122`, `:1134`), which are `setRoi`'s clamped
  bounds — the roi intersected with the one-pixel inset. So the border ring of an RGB image
  survives a `Shadows` row untouched where the three grey arms rewrite it. Neighbours are
  then read with no bounds test at all (`:1136-1140`), which is safe precisely because of
  that inset.

The float arm's own trap is smaller and sharper: `scale = 1f/scale` at `:596`, whose comment
is *"multiplication factor (multiply is faster than divide)"*. `1f/9f` is not a ninth, so
`sum/9` and `sum*(1f/9f)` are different float32 numbers, and the accumulation is nine
products and eight adds each rounded to single precision. A float64 accumulator is a third
answer again.

Alpha is not convolved, it is replaced: `:1181` writes `0xff000000 | …`, so a pixel that
arrived transparent leaves opaque.

## 4. The window clamps by replicating the edge, and three pointers say so

`ByteProcessor.java:528-541`, `ShortProcessor.java:674-685` with `:718`, and
`FloatProcessor.java:603-614` with `:645` are the same lines three times — the two `filter3x3`
classes split them, because the column step lives inside each arm of their switch and
`ByteProcessor`, having no switch, keeps it in the same block:

```java
int p6 = p - (roiX>0 ? 1 : 0);              // v4 v5 v6's row, one column back
int p3 = p6 - (y>0 ? width : 0);            // the row above, or this one
int p9 = p6 + (y<height-1 ? width : 0);     // the row below, or this one
...
if (x<width-1) { p3++; p6++; p9++; }
```

What they compute is not obvious from the pointers and is the whole of their behaviour:
columns `max(x-1,0), x, min(x+1,w-1)` and rows `max(y-1,0), y, min(y+1,h-1)`. **Edge
replication**, in both axes. `image_processor.neighbourhood_3x3` is those fourteen lines
written once, and the reason it is one function rather than three is that reading them three
times is how the fourth reader gets the clamp wrong.

Two consequences worth having in hand:

* **The window reads outside the roi.** With `roiX > 0` the left column of the window is
  `roiX-1`, a column the filter will not write. A roi is where the answer lands, not what it
  is computed from.
* **A one-pixel-wide image collapses the window rather than failing.** `x<width-1` is false
  throughout, so all three columns are column 0 and the nine coefficients multiply three
  distinct pixels. `column8` and `row8` are that case measured, and the consequence is
  checkable without the reference: a kernel whose rows sum to zero annihilates a 1-wide
  image, whatever its pixels are.

The alternative edge rule — treat outside as zero — moves **36 of the 48** 8-bit direction
rows. The twelve that hold are the reason that is a test rather than an assertion: all eight
`impulse8` rows hold because that specimen's background *is* zero, and exactly two of the
eight hold on each one-pixel specimen — `north` and `south` on `row8`, `east` and `west` on
`column8`. Those four are the kernels whose outer row (or column) coefficients cancel:
`north` is `1 2 1 / 0 1 0 / -1 -2 -1`, so on a one-row image replication makes the top and
bottom contributions equal and opposite and a zero pad makes them both nothing. Same answer,
two different reasons.

## 5. `Shadows Demo`'s refusal is measured twice, in two JVMs, through two channels

`setup:16-19` is the only branch in this class that stops anything:

```java
if (imp!=null && imp.getStackSize()>1 && arg.equals("demo")) {
    IJ.error("Shadows Demo does not work with stacks.");
    return DONE;
}
```

Three terms, all of which must hold — so eight of the nine rows cannot reach it however deep
the stack in front of them is, and `Shadows Demo` cannot reach it on a single image. The
reference drives all thirty combinations of ten arguments against no image, one plane and
seventeen, and **exactly one of the thirty** returns anything but `DOES_ALL +
SUPPORTS_MASKING`:

```
setup  plain8  setup  demo  -  -  n17  ...  OK  -  4096  -  Shadows Demo does not work with stacks.
```

**The oracle could take that arm because `IJ.error` is not a dialog in a JVM with no
`ImageJ`.** `IJ.showMessage` is `if (ij!=null) … else System.out.println(msg)`
(`IJ.java:805`, `:816-817`), and the env table's `ij.instance` row records that `ij` really
was null. So the message came back out of `IJ.getErrorMessage()` (`:868-872`) — a one-slot
mailbox that drains as it is read — rather than off somebody's screen.

`command-effects.a.tsv:281` is the same sentence measured a second way, in a real Fiji
through the Log:

```
log=none>(Fiji Is Just) ImageJ: Shadows Demo does not work with stacks. \n ;
threw=java.lang.RuntimeException: Macro canceled
```

Three differences between the two readings, all of them the harness's rather than the class's.
`tools/command_effects.js:2333` sets `IJ.redirectErrorMessages(true)`, which sends the text to
`IJ.log` instead of a dialog (`IJ.java:845-846`); the `(Fiji Is Just) ` prefix is
`imagej-legacy` rewriting the literal `"ImageJ"` at `IJ.java:842`; and the throw is
`Macro.abort()` unwinding on a thread named `Run$_cef`, where under `jjs` the thread is
`main` and the abort is a flag nobody reads.

**The row therefore *runs*.** The arm is `IJ.error`, which `ij.py` has — the same answer as
`Montage to Stack...` (#336) and `Images to Stack` (#337), and the third row in three
tickets whose whole behaviour is a refusal this port can reproduce exactly.

## 6. The demo loop undoes itself only when the selection is not a rectangle

`run`'s `demo` arm is twenty turns of the compass, and after each direction it calls
`update` (`:52-57`):

```java
imp.updateAndDraw();
IJ.showStatus(i+"/"+iterations);
IJ.wait(50);
ip.reset();
```

`ip.reset()` is a **no-op when the processor has no snapshot** (`ByteProcessor.java:175-178`,
and the same three lines on the other three subclasses), and
`PlugInFilterRunner.java:243` takes a snapshot for a `SUPPORTS_MASKING` filter **only when
`ip.getMask() != null`** — that is, only when the selection is not a rectangle. `Shadows`
asks for no `SNAPSHOT` flag.

So the same loop has two answers, and they are nothing alike. The reference measures both:

| state | out_md5 | |
| --- | --- | --- |
| `snapshot` | `c99f181f942eaaa1b1ac2b90647316b5` | **equal to `in_md5`** — every direction undone, the image ends where it started |
| `nosnapshot` | `3449c9e5e332f1dbb81505cd739fbf3f` | 160 composed convolutions; the 3x5 specimen ends at zero |

An ordinary click — whole image, or a rectangular selection — takes the second. A
lasso or an oval takes the first, and the animation is what the user sees on the way.

**The `value` column of those two rows is `-`, and that is a statement.** `IJ.showStatus`
writes to `ij.getStatusBar()` behind an `ij!=null` test, so in this JVM the eight-per-iteration
status line leaves no trace the oracle could read; a count there would have been the script's
own arithmetic wearing a measurement's clothes. The 160 is pinned in
`tests/test_shadows.py` against PyFiji's recorder and against the source — `8 × 20` — and is
labelled a reading.

## 7. Three orders for eight directions

Worth knowing because two of them are decoration and one decides the pixels.

| where | order |
| --- | --- |
| `IJ_Props.txt:256-263`, the menu | north northeast east southeast south southwest west northwest |
| `Shadows.java`, the method declarations | north south east west northwest southeast northeast southwest |
| `run:28-35`, the demo loop | north northeast east southeast south southwest west northwest |

The first and third agree — clockwise — and the second does not. `shadows.DEMO_ORDER` is the
third and `shadows.KERNELS`' insertion order is the second, so the two are separate names in
the module and a test asserts they differ.

## 8. What the port reaches, and the four things it names instead

Transcribed whole: `Shadows.setup`, `run`, `update` and the eight directions;
`convolve3x3` on all four processors; `image_processor.neighbourhood_3x3` and the
type dispatcher; `float_processor.java_int_div`; `ImagePlus.update_and_draw`.
`src/pyfiji/ij1/shadows.py` contains **no `raise NotTranscribed` at all** — the second
module in a row to arrive that way, and the first to do it while answering nine rows.

| where | what is named rather than written |
| --- | --- |
| `Shadows.java:36-39` | `if (IJ.escapePressed()) { IJ.beep(); break; }` is written out and is a *condition*, not a gap. `:26`'s `IJ.resetEscape()` clears the flag first, so a press has to land **during** the loop — which is what a key press does, and what the test stands in for by setting the flag from inside `IJ.wait`. |
| `ImagePlus.java:315-331` | `updateAndDraw`'s stack re-sync and `notifyListeners(UPDATED)`. The re-sync copies the current slice's pixels onto `ip` when the two have drifted into separate arrays; ADR 0007 makes `planes` the one store, so there is nothing to drift. There is no `ImageListener` registry in this port at all. |
| `ColorProcessor.java:1124`, `:1127`, `:1130` | `p1 = 0; p4 = 0; p7 = 0;`, every one overwritten by `p1=p2` on the first pass. Dead in ij1. So is `:1166`'s `else if(gsum<0)` against red's and blue's plain `if` — three spellings, one behaviour. |
| `ColorProcessor.java:1186-1188` | `showProgress` every `roiHeight/25` rows. Left out rather than recorded, because it writes through a `progressBar` field this transcription has no instance of and inventing a recorder would put a third spelling of the progress contract in the tree. |

And one refusal a click can reach, which is not this class's: `setup` ends in
`IJ.setupDialog(imp, DOES_ALL+SUPPORTS_MASKING)` (`:20`), whose stack arm is a modal
`YesNoCancelDialog`. ~~`ij.setup_dialog` refuses it by name~~ — **built by
[#620](https://github.com/aseeber/PyFiji/issues/620)**, so the arm asks *Process all N
images?* and answers `DONE`, `flags|DOES_STACKS` or `flags`; it is still not this class's,
and it is what `Gaussian Blur...` and every other `DOES_ALL` filter reaches. A single-plane
image takes `IJ.java:1293`'s bare return and never sees it.

## 9. What the reference's `setup` group is the suppressed arm of

The oracle installs macro options before its `setup` group and renames its thread
`Run$_shadows`, because `Macro.getOptions()` gates on the thread's name
(`Macro.java:86-95`) and an options string set from a thread called `main` is an entry
nothing can read. With options in force, `IJ.setupDialog` takes `IJ.java:1266`'s bare
`return flags` — the arm a user reaches by clicking **No**.

That is ij1's own suppression mechanism and it is also a fork in ij1's own code, so those
thirty rows are evidence about one arm of two. `docs/wayfinder/the-macro-fork.md` is the
account of the fork; `shadows-env.tsv`'s `macro.options` row is where this table records
which side of it the cells are on, and `tools/shadows_survey.py` installs the same string on
PyFiji's side so the two are compared on the same arm.

The ten arms of `IJ.setupDialog` itself are `tools/macro_fork_arms.js`'s and are not
re-measured here.
