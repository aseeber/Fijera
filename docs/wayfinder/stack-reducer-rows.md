# `Image ▸ Stacks ▸ Tools  ▸ Reduce...` — the row runs, and the class reduces along two axes and rescales exactly one of them

[#390](https://github.com/aseeber/PyFiji/issues/390). `ij.plugin.StackReducer`, 105 lines, one
row, and the second of the three classes that were left in `Image ▸ Stacks ▸ Tools ` at the
specimen-dependent tier — `ij.plugin.StackPlotter` is now the only one. It runs: **572
reference cells over 44 calls, 572 agree, 0 disagree, nothing gated**.

Everything below is measured unless a paragraph says otherwise.
`tools/stack_reducer_reference.js` is ij1 measuring itself under `jjs -cp ij-1.54p.jar` with no
Fiji running and no preferences loaded; `docs/wayfinder/stack-reducer-reference.tsv` and
`-env.tsv` are what it wrote; `tools/stack_reducer_survey.py --compare` diffs PyFiji against it
cell by cell, and `tests/test_stack_reducer.py` is the suite. `src/pyfiji/ij1/stack_reducer.py`
is the module.

Three doors are driven. `reduceStack(ImagePlus,int)` and
`reduceHyperstack(ImagePlus,int,boolean)` are public and take what the dialog would have
produced; `run(String)` is the click, driven under macro options because
`GenericDialog.showDialog` `dispose()`s instead of showing when `Macro.getOptions()` answers
(`GenericDialog.java:1509-1512`).

The findings are **defects in ij1 that a faithful port has to reproduce**, and they are
transcribed rather than repaired.

## 1. The class reduces along two axes and rescales exactly one of them

`reduceHyperstack` takes a boolean and honours it everywhere but the calibration:

```java
int zfactor = reduceSlices?factor:1;                  // :78
int tfactor = reduceSlices?1:factor;                  // :79
…
Calibration cal = imp.getCalibration();               // :99
if (cal.scaled()) cal.pixelDepth *= zfactor;          // :100
```

`:99-100` is the **only** statement in the class that reads a calibration, `frameInterval` is
not mentioned anywhere in the 105 lines, and `zfactor` is pinned to 1 on the T arm — correctly,
since Z was not touched. So a reduction in T rescales nothing at all.

Measured on one specimen, one boolean apart. `hcal` is `5×4`, `c2 z3 t4`, `pixelDepth=2.0` in
microns and `frameInterval=0.5` in seconds:

| case | axis | slices | `pixelDepth` | `frameInterval` |
| --- | --- | --- | --- | --- |
| `hcal.z2` | Z, factor 2 | 24 → 16 | 2.0 → **4.0** | 0.5 → 0.5 |
| `hcal.t2` | T, factor 2 | 24 → 12 | 2.0 → 2.0 | 0.5 → **0.5** |

The second row dropped every other frame and came back claiming the same half-second between
the ones it kept. Both rows are `scaled=true`, so this is not the guard failing — it is the
statement under the guard naming one axis.

`reduceStack` has the same statement at `:70-71` with `factor` in place of `zfactor`, and there
it is right: a non-hyperstack's slice list *is* the Z axis. `cal8.f2` reads `2.0 → 4.0` and
`cal8.f3` reads `2.0 → 6.0`.

## 2. And the test that decides whether to rescale at all cannot see the time axis

`Calibration.scaled()` is `Calibration.java:92-94`:

```java
return pixelWidth!=1.0 || pixelHeight!=1.0 || pixelDepth!=1.0 || !unit.equals("pixel");
```

Three pixel sizes and the **spatial** unit. `frameInterval` is a public field two declarations
above (`Calibration.java:25`) and is not among them, so an image calibrated in time and in
nothing else answers `false` — and the one arm that does rescale is skipped along with
everything else.

`tcal8` is that image: `5×4`, `c1 z1 t6`, every spatial number at its initialiser, `unit` still
`"pixel"`, `frameInterval=0.5`, `timeUnit="sec"`. It is a six-frame movie.

| case | before | after |
| --- | --- | --- |
| `tcal8.f2` | 6 frames, `1.0,1.0,1.0,pixel,0.5,sec`, `scaled=false` | 3 frames, `1.0,1.0,1.0,pixel,0.5,sec`, `scaled=false` |

Both doors ask the same question — `reduceStack:71` and `reduceHyperstack:100` are the same
call — so this holds however the row is reached.

Note what §1 and §2 are *not*: they are not one finding twice. §1 is a statement that names the
wrong axis and fires; §2 is a predicate that cannot see the axis at all and so stops the
statement firing. An image with both calibrations (`hcal`) shows the first; an image with only
the time one (`tcal8`) shows the second.

## 3. The progress bar is graded against the wrong stack, and only one of the two methods has one

`:85` computes the **destination** size and `:90-91` reports the **source** index against it:

```java
int n = channels*slices2*frames2;                     // :85
…
int i = imp.getStackIndex(c, z, t);                   // :90
IJ.showProgress(i, n);                                // :91
```

`ProgressBar.show(int,int)` is `(abs(currentIndex)+1)/abs(finalIndex)`
(`ProgressBar.java:118-126`), and its javadoc asks for a zero-based index
(`IJ.java:778-784`). `getStackIndex` is one-based. So the fraction is wrong twice: once by the
`+1` on a one-based index, and once by the whole reduction factor.

Measured — the last fraction before `:102`'s `IJ.showProgress(1.0)` resets it:

| case | factor | slices | last fraction | arithmetic |
| --- | --- | --- | --- | --- |
| `hzt.z1` | 1 | 24 → 24 | **1.0416666666666667** | 25/24 |
| `hzt.z2` | 2 | 24 → 16 | **1.5625** | 25/16 |
| `hzt.z3` | 3 | 24 → 8 | **2.625** | 21/8 |
| `s8.hyper2` | 2 | 7 → 4 | **2.0** | 8/4 |

The identity reduction reports 104%, which is the `+1` on its own; the rest add the factor.
This is the class [#408](https://github.com/aseeber/PyFiji/issues/408) found one submenu over —
`XYCoordinates.java:132`'s `showProgress(z+1, slices)` — with a second error riding on it.

**And `reduceStack` reports nothing at all.** `:62` is `if (virtual) IJ.showProgress(i, n)` and
`reduceHyperstack:91` is not guarded, so the same stack halved through the two doors gives:

| case | door | `progress` |
| --- | --- | --- |
| `s8.f2` | `reduceStack` | `[]` |
| `s8.hyper2` | `reduceHyperstack` | `[0.5, 1.0, 1.5, 2.0, 1.0]` |

Two methods in one class, one of them silent on every resident stack and the other wrong on
every stack at all. `virtual` is `stack.isVirtual()`, false for every stack ij1 holds in memory
and — for the reason §8 gives — false for every stack PyFiji has.

## 4. Two methods, one dialog field, opposite failures on a zero

`:50` is the whole of the validation:

```java
factor = (int) gd.getNextNumber();                    // :50
```

No range test, no `<1` guard, and `getNextNumber` answers `Double.NaN` for text it cannot parse
(`GenericDialog.java:1217-1220`), which JLS §5.1.3's `(int)` turns into **0**. A zero then
reaches both methods and they do opposite things with it:

* **`reduceHyperstack` raises.** `:83`'s `slices/zfactor` and `:84`'s `frames/tfactor` divide by
  it, and exactly one of the two is the zero on any given click. Measured: `hzt.f0z` and
  `hzt.f0t` both come back `java.lang.ArithmeticException: / by zero` with the image untouched —
  `size=24`, all 24 labels, the original probes.
* **`reduceStack` does not.** `:61` is `for (int i=1; i<=n; i+=factor)`: with a zero step it
  appends slice 1 until the heap is gone. §5 is why that half is a reading.

The reachable half of it is `run.hzt.nan`, which is the click a user makes by typing a word into
the field — `reduction=abc`, on a hyperstack so that the failure terminates:

```
outcome  THREW
note     java.lang.ArithmeticException: / by zero
log      Numeric value expected in run() function\n \n\t Dialog box title: "Reduce Size"
         \n\t Key: "reduction"\n\t Value or variable name: "abc"
```

The log is `GenericDialog.java:1223-1227`'s own `IJ.error("Macro Error", …)`, which fires and
then **returns NaN anyway**: `wasCanceled()` is still false at `:49`, so the row goes on and
divides by the zero the cast made. PyFiji reproduces that message byte for byte, which is what
puts it in the graded table rather than in a paragraph.

## 5. What the reference does not reach, and why

Four things, each named rather than left as an absence.

**The `reduceStack` zero, and it is the one that could not be measured.** An oracle cannot bound
an unbounded loop: the case's thread would survive the twenty-second `join`, the driver would
`Runtime.halt(1)` and the whole 44-row table would be thrown away for one cell. So the
`reduceHyperstack` half of §4 is a measurement and the `reduceStack` half is a **reading** of
`:61`. `stack_reducer.reduce_stack` transcribes it as a `while` loop for that reason: a
`range(1, n + 1, factor)` would raise `ValueError` where ij1 spins, and a port that survived a
click Fiji does not survive is the wrong kind of better.

**Negative factors**, for the same reason: `:61` with a negative step never reaches `i>n`, and
`reduceHyperstack:88`'s `z+=zfactor` walks away from `slices`. Both hang. Nothing a click can
produce is negative without passing through `:50`'s cast first, so this is a property of the
public doors and not of the row.

**The `VirtualStack` arm.** `run:24-29` is

```java
if (!hyperstack && (stack instanceof VirtualStack)) {
    int previousSize = stack.size();
    ((VirtualStack)stack).reduce(factor);
    if (stack.size()<previousSize)
        return;
}
```

and the arm is unreachable — **for a reason that changed at
[#581](https://github.com/aseeber/PyFiji/issues/581) while the conclusion did not**. It used to
be *"PyFiji has no `VirtualStack` at all"*; `ij1/virtual_stack.py` is that class now. What keeps
the arm dead is that `run:24` asks `imp.getStack()`, and `image_stack.stack_of` builds a
**resident** `Stack` whose `is_virtual` is ij1's own base-class `false`
(`image_stack.py:695-708`) — the port's *"is this image virtual?"* lives on `imp.planes`. And
`VirtualStack.reduce` is the **names half** of that class, which `ij1/virtual_stack.py` refuses
by name, so it is still a method no class here has. The block is a comment in the port rather
than a statement, because writing the call would put an `AttributeError` in a branch nothing
can take; the four `if virtual:` arms around it *are* written, because there the name exists and
only the answer is constant. `tests/test_stack_reducer.py` pins ij1's six lines against the
pinned source so the absence is checked rather than asserted.

**It is also the fourth of the four reduction paths, and the only one that leaves the
calibration alone.** `:28` returns before `reduceStack` is ever called, so a virtual stack
reduced in place keeps its `pixelDepth` where its resident twin gets `pixelDepth *= factor`.
Read off `:24-29` and `VirtualStack.java:343-356`, not measured.

**The dialog as a window.** `showDialog:44-48` is driven under macro options on both sides, so
what is measured is the *values* it produces and not its layout. `env.windows.open` is 0 and
`env.frames.up` is 0 on every run.

## 6. What a click leaves behind is the factor, and it survives a click that raised

`:11` is `private static int factor = 2` — the dialog's whole memory between clicks, and the
only thing a click leaves behind once the image is closed. `env.factor.static.initial` is **2**
on an unloaded JVM.

Measured as memory rather than asserted, which needs two cases in order:

| case | options | stack | `factor.after` |
| --- | --- | --- | --- |
| `memory1` | `reduction=3` | `s16`, 6 → 2 | **3** |
| `memory2` | `suppress` — no `reduction=` key at all | `s16`, 6 → 2 | **3** |

`memory2` names no factor, so `getNextNumber` falls back to the field's own text
(`GenericDialog.java:1203-1205`) — which is `IJ.d2s(factor, 0)`, the static — and reduces by
three. A survey that reset the static per case would have agreed with itself on both rows and
measured nothing, which is why `stack_reducer_survey.all_answers` is one ordered pass with a
single reset at the front.

**And it survives a case that raised.** `run.hzt.nan` leaves `factor` at **0**, and the next
three cases — `run.one8`, `run.hcomp`, `run.noimage` — all report `factor.after=0` because each
of them refuses before `showDialog` and never writes it. A user who mistypes the field and then
clicks `Reduce...` on a single image has a `Reduce Size` dialog waiting with `0` in it.

## 7. The `size==1` refusal changes nothing but the message

`:20-21` is the row's only refusal:

```java
if (size==1 || (imp.getNChannels()==size&&imp.isComposite()))
    {IJ.error("Stack or hyperstack required"); return;}
```

Both halves were measured — `run.one8` on a one-slice image and `run.hcomp` on a
`CompositeImage` whose three slices are three channels — and both log
`Stack or hyperstack required`.

The first half is the interesting one, because **the mutation pass measured what it is worth**.
Changing `size==1` to `size<1` moves **4 cells** of 572, and only one of them is about the
image: `run.one8` goes on to `reduceStack` with `n=1`, keeps slice 1, and comes back with the
same size, the same label and the same probe. The other three are `factor.after` on the cases
downstream, because a refusal that does not fire runs `showDialog` and writes the static. So on
the image itself the guard is worth exactly one Log line — a one-slice reduction is a no-op
whether it is refused or performed.

The second half moves 8, because a composite that is nothing but channels *is* reduced along its
channel axis when the guard is gone.

## 8. Two declared locals nothing reads, and one expression computed twice

* `showDialog:43`'s `int n = stack.size()` is written and never read. It is why `showDialog`
  takes a `stack` parameter it does not otherwise use.
* `reduceHyperstack:86`'s `int count = 1` is written and never read; `:93`, the only statement
  that mentions it, is commented out in ij1's own source.
* `:90` and `:92` both compute `imp.getStackIndex(c, z, t)`, one line apart, with the same
  arguments, and `:94` uses the first. The port makes both calls; the mutation pass confirms the
  second is equivalent (§9).

All three are transcribed with their names kept, so a reader looking for the missing use finds
the line rather than an absence — `stack_combiner`'s arrangement for its three.

## 9. What the mutation pass settled

Eighteen mutants of the port, scored as cells of the 572 that stop agreeing, read off
`stack_reducer_survey.grade` — the shipped derivation, not a scratch diff. **Seventeen die.**

| mutant | cells disagreeing |
| --- | --- |
| the two axis factors are swapped | 112 |
| `slices2`/`frames2` round down | 86 |
| `reduceHyperstack` keeps the image's own dimensions | 17 |
| the progress index is made zero-based | 19 |
| the progress count is the source size | 18 |
| `reduceStack` reports progress unconditionally | 19 |
| `reduceStack` drops the slice label | 19 |
| `reduceHyperstack` drops the slice label | 19 |
| the composite half of the refusal never fires | 8 |
| `showDialog` never forces `reduceSlices` on a z-only hyperstack | 6 |
| the checkbox is offered whenever the image is a hyperstack | 6 |
| the dialog seeds from the field initialiser, not the static | 6 |
| the `size==1` refusal never fires | 4 |
| the factor is a plain `int()` cast | 4 |
| `reduceStack` does not rescale `pixelDepth` | 3 |
| `reduceHyperstack` rescales by `factor`, not `zfactor` | 2 |
| `reduceHyperstack` also rescales `frameInterval` | 2 |
| **the two `getStackIndex` calls are collapsed into one** | **0** |

The survivor is equivalent and is recorded as one rather than killed: `getStackIndex` is a pure
function of `(c, z, t)` and the three fields it clamps against, none of which the loop body
moves, so `:90` and `:92` cannot disagree. It stays two calls because ij1 has two.

**The pass also asked for a case the first table did not have.** *The factor is a plain `int()`
cast* scored **0** until `run.hzt.nan` was added: no case in the first grid handed the dialog
anything a `float()` could not parse, so the NaN arm of JLS §5.1.3 was unreached and a port that
raised `ValueError` where ij1 answers 0 would have graded green. The case that kills it is also
§4's, which is how the zero came to be measured at all.

**Two numbers in this table were wrong the first time it was run, and not because the mutants
changed.** The harness padded several mutants to the source line's exact width so the diff would
read cleanly — which left the file the same *size*, written inside the same *second*, and
therefore indistinguishable from the original to Python's import system, whose `.pyc` key is
`(mtime-in-seconds, size)`. Every mutant was scored against a cached bytecode of the unmutated
module and *slices2/frames2 round down* reported 19 instead of 86. The fix is three lines at the
head of `score()`: delete `__pycache__/stack_reducer.*.pyc` and call
`importlib.invalidate_caches()`. Recorded here because a mutation harness that silently scores
the original is the one failure mode a mutation pass cannot detect in itself — every number
comes back plausible.

## 10. What this row cost the tree

**One module and no new arithmetic.** `src/pyfiji/ij1/stack_reducer.py` is 4 methods and a
`reset()`, and everything it calls existed: `image_stack.stack_of`, `set_stack`,
`set_stack_dimensions`, `Stack.add_slice_processor`, `Stack.get_slice_label`,
`generic_dialog.GenericDialog`, `IJ.show_progress_index`. `tools/port_barrier.py`'s `MODULES`
moves 234 → 235 and `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` do not move at all — the second
landing in the sequence to add no refusal of any kind, and the first whose subject has a branch
PyFiji cannot execute and still costs nothing (§5).

**One function moved rather than copied.** `:50`'s `(int)` cast existed **three times** in the
tree under three private names — `xy_coordinates.java_int_cast`,
`grouped_z_projector._java_int:251` and `montage_maker._java_int:156`, the last two covering
only the NaN arm on the argument that a dialog's numeric field cannot produce an infinity (it
can: `Tools.parseDouble` parses the literal `Infinity`). A fourth copy is the shape
[#141](https://github.com/aseeber/PyFiji/issues/141),
[#168](https://github.com/aseeber/PyFiji/issues/168) and
[#198](https://github.com/aseeber/PyFiji/issues/198) each found *after* it had drifted, so the
first one's body moved to `image_plus.java_int_cast`, beside `java_round`, `java_round_to_int`
and `java_double_string`, and `xy_coordinates` imports the name it used to define.
`tests/test_xy_coordinates.py:567-571` still pins all three arms and its mutation fixture still
rebinds the module global. **The two private spellings are left standing and are a debt, not an
oversight**: both have measured references keyed to their own modules and collapsing them is a
ticket of its own.

**Nothing of anybody else's absence was bought and nothing of anybody else's was needed.**
`tests/test_gel_analyzer.py`'s `unanswerable` count does not move either, which is the first
difference from #387's template: `command-effects.tsv`'s `Reduce...` row names
`img.n, img.dims, img.px, img.labels, img.thr` on both passes and all five are already in
`command_survey.PRODUCED`.
