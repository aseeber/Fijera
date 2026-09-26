# `Image ▸ Color ▸ Make Composite` dispatches on a private static, and the arm that fires rewrites the user's image nine statements above the Cancel that would have stopped it

[#357](https://github.com/aseeber/PyFiji/issues/357), the one row backed by
`ij.plugin.CompositeConverter` (`ij/plugin/CompositeConverter.java` in the pinned 1.54p
tree). `IJ_Props.txt:140` registers it as `color08="Make Composite",ij.plugin.CompositeConverter`
with no argument.

PyFiji's side is `src/pyfiji/ij1/composite_converter.py` — which already held the class's two
statics from [#90](https://github.com/aseeber/PyFiji/issues/90) and opened with the words
*"Not the row."* — plus, in `src/pyfiji/ij1/composite_image.py`, two new functions
(`new_composite`, `reset`) and two repairs (`wrap`'s `:62-63` arm, `rgb_stack_of`'s three
slice labels), and one field on `src/pyfiji/ij1/image_plus.py` (`dimensions_set`).

The evidence is `docs/wayfinder/composite-converter-reference.tsv`: **971 rows over 48 cases
and eleven specimens**, built by `tools/composite_converter_reference.js` under
`jjs -cp ij-1.54p.jar` with no Fiji running, and diffed by
`tools/composite_converter_survey.py --compare`. `docs/wayfinder/composite-converter-env.tsv`
carries the provenance and the eleven specimen digests the two sides join on.
`tests/test_composite_converter.py` reads the same table back.

**No Fiji launch, no desktop.** `tools/fiji_locks.py` classifies the oracle **neither**, the
thirty-fourth consecutive one, and `docs/wayfinder/fiji-locks.md` §3 carries the paragraph
about what that cost here: three of the four arms end in `ImagePlus.show()`, so the bucket
was bought by one assignment rather than inherited.

## 1. Four arms, and the one that fires is chosen by a `private static boolean`

`run`'s whole dispatch is three tests:

```java
if (imp.isComposite()) { ... return; }                                     // :16-23
int c = imp.getNChannels(); int z = ...; int t = ...;                       // :24-26
boolean threeSliceStack = imp.getStackSize()==3 && z==3;                    // :27
if (imp.getBitDepth()==24) { ... }                                          // :28
else if (c>=2 || (IJ.macroRunning()&&c>=1) || threeSliceStack) { ... }      // :47
else IJ.error("To create a composite, ...");                                // :77-78
```

`IJ.macroRunning()` is `IJ.java:434-436` — `return macroRunning`, the bare field, which only
`IJ.run` (`:324-327`), `IJ.open(String)` (`:1957-1962`), `IJ.openImage` (`:1983-1985`) and
`IJ.newImage` (`:2380-2382`) write. It is **not** `IJ.isMacro()`, which is
`macroRunning || Interpreter.getInstance()!=null` (`:440-442`) — and this same method asks
*that* one at `:45` and again at `:74`. Three questions about macros in thirty lines, two
predicates, and the one that decides which arm fires is the narrower of the two.

`docs/wayfinder/macro-fork.tsv:172` recorded the row as
`structural:macro-running@CompositeConverter.run:47` with `reference_arm` and `click_arm`
both `unread` and the verdict *"needs a reading"*. The reference's two doors are that
reading. They differ in `macroRunning` — set by reflection in the oracle, by
`IJ.set_macro_running` here — and in nothing else; `Macro.setOptions` is set identically on
both, because it is what stops `GenericDialog.showDialog` from going modal
(`GenericDialog.java:1509-1512`) and not what `:47` asks.

**That table's own cell is left as it is, and deliberately.** `macro_fork.verdict`
(`tools/macro_fork.py:3040-3065`) derives `needs a reading` from whether the *family*
`macro-running` is in its `UNRULED` set — a ruling about every row that forks on that
predicate, not about this one — so hand-editing row 172 would be writing a conclusion into
a derivation. What this row supplies is the evidence one such ruling would be made from, and
it is here rather than there.

Five of the eleven specimens answer the two doors differently, and every one of the five is
a single-channel image:

| specimen | shape | `plain` | `running` |
|---|---|---|---|
| `g8one` | `1x1x1`, 8-bit | `IJ.error`, `Macro.abort` | composite, `1,1,1` |
| `g8z2` | `1x2x1` | `IJ.error`, `Macro.abort` | composite, `2,1,1` |
| `g8t3` | `1x1x3` | `IJ.error`, `Macro.abort` | composite, `1,1,3`, hyperstack |
| `g8z17` | `1x17x1` | `IJ.error`, `Macro.abort` | composite, `1,17,1`, hyperstack |
| `g16z16` | `1x16x1`, 16-bit | `IJ.error`, `Macro.abort` | composite, `1,16,1`, hyperstack |

The other six agree across the doors: the two RGB specimens take `:28` first, `g8c2` and the
two composites take arms that never read the flag, and `g8z3` takes `threeSliceStack`.

**`aborted` is a column and not a footnote.** `:78` is `IJ.error(String)`, the *one-argument*
overload, whose body ends in `Macro.abort()` off any thread whose name does not end
`JavaScript` (`IJ.java:823-829`) — so the five `plain` refusals each set the abort flag as
well as the message. `ij1/ij.py`'s `error` reaches the same flag by the route its own
docstring documents (a single positional lands in `title`, and `title is not None` aborts).

## 2. The same three planes, two axes, three answers

`g8z3` and `g8t3` are **the same pixels** — `env.pixels.g8z3` and `env.pixels.g8t3` are both
`a2d86fc18b5a7b9b4772f72e2c91d5fe` — and they differ only in whether the builder called
`setDimensions(1,1,3)`. `:27`'s `threeSliceStack` is `getStackSize()==3 && z==3`, so it is
true for the first and false for the second, and the row answers:

| | `plain` | `running` |
|---|---|---|
| `g8z3` (`1x3x1`) | `3,1,1`, slices relabelled `Red\|Green\|Blue`, composite | the same |
| `g8t3` (`1x1x3`) | `IJ.error`, nothing touched | `1,1,3`, composite, `openAsHyperStack` |

Three answers for one set of planes, and the axis they were declared on decides two of them.
Nothing on screen distinguishes a three-slice stack from a three-frame movie of the same
planes, and `Image ▸ Properties...` is the only door that sets the difference.

`rgb3` is the case that says `threeSliceStack` is computed for images that can never reach
the arm it guards: it is `true` there too (`dispatch/rgb3/threeSliceStack`), and `:28` takes
the image nineteen lines before `:47` could read it.

## 3. The arm that fires writes to the user's image nine statements above the Cancel

```java
if (threeSliceStack) {
    imp.setDimensions(3,1,1);                    // :49
    ImageStack stack = imp.getStack();           // :50
    stack.setSliceLabel("Red",1);                // :51
    stack.setSliceLabel("Green",2);              // :52
    stack.setSliceLabel("Blue",3);               // :53
}
...
GenericDialog gd = new GenericDialog("Make Composite");   // :59
gd.addChoice("Display Mode:", modes, mode);               // :60
gd.showDialog();                                          // :61
if (gd.wasCanceled()) return;                             // :62
```

Four writes to the caller's image, then a dialog, then a return that undoes none of them.
There is no `Undo.setup` anywhere in the 119 lines of this class and no saved copy of the
old dimensions, so *Cancel* leaves a three-slice stack re-cut into three channels with its
slices renamed `Red`, `Green` and `Blue`.

**The writes are measured and the ordering is read.** `run/g8z3/plain/src.dims` is `3,1,1`
and `run/g8z3/plain/src.labels` is `Red|Green|Blue` on both doors — the *source*, after the
call, and `src.composite` is `false` beside them, so what the user is left with is a plain
image that has been re-labelled and re-cut. That the writes precede the cancel is read off
`:49-53` against `:62`, because a macro-mode `showDialog` cannot cancel at all
(`GenericDialog.java:1509-1512` disposes and returns with `canceled` never set) and a real
Cancel needs a pointer on a dialog, which is the `desktop` lock.

This is `ij.plugin.CircularRoiMaker`'s finding
([#355](https://github.com/aseeber/PyFiji/issues/355)) in a different menu, and the pair is
worth reading together: there the unguarded write is `drawRoi()` one statement above the
**refusal**, here it is four writes nine statements above a `return` ij1 itself takes. Both
classes arm nothing that could put the state back, and this one is the worse of the two
because the undo it lacks is one a user asked for by pressing Cancel.

## 4. Two objects and not one, and this is the row that made identity observable

`composite_image.wrap`'s docstring has said since
[#43](https://github.com/aseeber/PyFiji/issues/43) that ij1's `new CompositeImage(imp, mode)`
*"produces a **different object** with a new `setID()`"* while PyFiji returns the image it
was handed, and that *"a ticket that makes identity observable owns the difference"*. This is
that ticket.

`run` hides its argument and shows the result (`:71`, `:76`), so *which object is in front
and what happened to the other one* is the row's whole observable. `cur.same` is the column:
it is `false` on all **seventeen** of the twenty-six `run` cases that reach a constructor
and `true` on the other nine — the five `plain` errors, which build nothing, and the four
already-composite cases, which `:16-23` returns from — and `src.composite` is `false` beside
every one of the seventeen: **the image ij1 leaves behind is still a plain image**, not the
composite.

`composite_image.new_composite` is `wrap` over a sibling: a second `ImagePlus` built over the
*same* `PlaneSource` — because `:58`'s `stack2` is the argument's own `ImageStack`, so the
two images draw the same pixels — carrying calibration (`:76`), the original `FileInfo`
(`:77-82`), the `Info` property (`:83-85`), the properties array (`:86`), the selection
(`:93`) and the overlay (`:94`). `wrap`'s docstring listed the last four as *"not
transcribed"* on the grounds that *"the wrap is carrying them across to a new object, and
PyFiji mutates the one it has"*; there is a new object now.

`set_dimensions` rebinds the *field* rather than the source (`image_plus.py:1155`), which is
what lets `g8z2`'s composite be `2,1,1` while the image it came from is still `1,2,1` — two
readings of one array, which is what ij1 has too.

**`getRGBStack` was missing three slice labels and nothing could see it.**
`CompositeImage.java:465-467` is `stack.addSlice("Red", r)`, `"Green"`, `"Blue"`, quoted in
`composite_image.rgb_stack_of`'s own docstring since #90 and absent from the code under it.
#90's reference reads a merged stack's labels off `RGBStackMerge`, and this arm's output only
becomes a *named* stack once a row shows it: `cur.labels` on `rgb1` is the cell that found
it, on all four of that specimen's cases, and `statics/rgb1/out.labels` is the same absence
through the other door.

## 5. `dimensionsSet` is not a dimension, which is why ADR 0007 can carry it

`CompositeImage.java:62-63` is

```java
if (channels==1 && stackSize<=MAX_CHANNELS && !imp.dimensionsSet)
    channels = stackSize;
```

`wrap`'s docstring called this an arm with no case — all three of #43's call sites require
more than one channel — and said that *"inventing `dimensionsSet` to express one would be
inventing the field the ADR removed"*. Both halves were wrong by one row. `:47`'s arm hands
the constructor a **single-channel** stack whenever `IJ.macroRunning()` is true, and
`dimensionsSet` is not one of the three dimensions: it is a record of whether anybody
declared the axes, which is a fact about history that a shape cannot supply. `custom_luts` is
the same kind of bit and its comment says the same thing — *somebody chose these*.

One writer (`ImagePlus.java:1290`, the last statement of the four-argument `setDimensions`)
and one reader (this line). `image_plus.ImagePlus.dimensions_set` carries it, and
`new_composite` copies the **argument's** flag onto the sibling before wrapping, because
`:62` reads it off the image handed to the constructor rather than off the object being
built.

The measurement is the `g8z2`/`g8t3` pair under the `running` door: the same rule, one flag
apart.

| specimen | `dimensionsSet` | `cur.dims` | `cur.hyper` |
|---|---|---|---|
| `g8z2` (`1x2x1`, built by the stack) | false | `2,1,1` | false |
| `g8t3` (`1x1x3`, `setDimensions` called) | true | `1,1,3` | true |

`g8z17` is the third reading and it is the bound: 17 slices is more than `MAX_CHANNELS`, so
the arm is skipped whatever the flag says, and the image comes back a **one-channel
composite** — `cur.composite=true` with `cur.dims=1,17,1`.

**Building the arm found one specimen in this tree that ij1 cannot make.**
`tests/test_stack_reverser.py::test_the_composite_arm_refuses_by_naming_what_it_wants`
wrapped a bare four-slice single-channel image and called the result *"a one-channel
composite"*, which it was — here. In ij1 the same four lines produce a **four-channel** one,
because nobody had declared the axes. The test now calls `imp.set_dimensions(1, 4, 1)`
first, which is how ij1 makes a one-channel composite too, so the specimen is the same image
on both sides rather than the same code with a missing branch. That is the whole argument
for transcribing an arm somebody ruled unreachable: the ruling does not only hide ij1's
behaviour, it lets a test build an object that has no original.

## 6. What a window makes unreachable, and what the running application is left holding

Both composite-building arms end the same way:

```java
ImageWindow win = imp.getWindow();
Point loc = win!=null?win.getLocation():null;
...
if (loc!=null) ImageWindow.setNextLocation(loc);      // :33, and again at :72-73
```

`ij.gui.ImageWindow.setNextLocation` (`ImageWindow.java:716-723`) is a static `Point` the
next window's constructor consumes and nulls (`:140-144`), and `ij1/image_window.py` has
`next_location`, which is the **cascade** this would override. PyFiji refuses by name, which
is the third call site in this tree to do so: `ij1/rgb_stack_converter.convert_to_rgb` on the
same static (`RGBStackConverter.java:65`) and `ij1/image_converter.convert_to_lab` inside a
larger absence. `composite_converter.NEXT_LOCATION_ABSENT` is the sentence, spelled once for
both of this class's sites.

**The statement above each call is not read either.** `:30` and `:70` are
`win!=null?win.getLocation():null`, and the value's *only* consumer is the refusal — so
`loc != null` and `win != null` are the same test, and the port makes the second. Asking the
handle for a number first could only fail: `ImagePlus.win` is held opaquely (`get_window`
describes a nine-method protocol that two unrelated classes implement, and the field is one
a caller may set directly), and a first draft that read `bounds()` off it died with
`TypeError` on `tests/test_converter_rows.py`'s stub window, whose `bounds` is a **tuple**.
`tests/test_composite_converter.py` passes a bare `object()` for that reason, which makes
the independence an assertion rather than a convenience.

**Every case the reference could reach runs past it.** A `jjs` JVM has no windows, so `loc`
is null and `:33` and `:72-73` are skipped — which is ij1's own guard and not an
accommodation. That is also why the label is `MENU_ROWS` and not `MENU_GAPS`: what puts a
label in the built set is `gel_analyzer.BUILT_LABELS`' rule — *the click
`docs/wayfinder/command-effects.tsv` recorded completes* — and row 172 there is a 17-slice
8-bit stack driven through `IJ.run`, which is `g8z17`/`running`, which runs to `ci.show()`.

In the running application the image does have a window, and then the state PyFiji is left
holding is worth stating rather than leaving to be discovered:

* **The 24-bit arm** refuses at `:33`, one statement after `:32`'s `makeComposite`. For a
  single-plane image that costs nothing — the constructor's own split leaves the source alone
  (`src.rawstack` 1). For a *stack* it costs everything: `convertRGBToComposite:104` has
  already deleted every slice of the argument, so the user's RGB stack is empty
  (`src.rawstack` 0, `src.px` the md5 of nothing) and the composite is unshown.
* **The dialog arm** refuses at `:72-73`, one statement after `:71`'s `imp.hide()`. The
  dialog has been answered, the composite has been built, the source has been hidden and
  nothing has been shown.

Neither is a mechanism-queue entry, because neither is what the reference measured; both are
the honest reading of one absent static on the half a window makes reachable.

`Image ▸ Type ▸ RGB Stack` on an RGB stack is the first caller to inherit the first of them,
and it is worth naming because a type check cannot see it:
`StackConverter.convertToRGBHyperstack:266` is a call into this row now,
`tests/test_converter_rows.py`'s stub window makes `:33` reachable, and the assertion there
that used to read *"the row converted nothing on the way to saying so"* is true of the pixel
**type** and false of the stack. That test now asserts the emptied stack by name rather than
letting the type check stand for it.

**What `Interpreter.batchMode` costs the table, exactly.** The oracle sets it so that
`ImagePlus.show()` takes `ImagePlus.java:496`'s headless arm on both doors; that falsifies
one conjunct of one statement, `:45-46`'s `IJ.isMacro() && !Interpreter.isBatchMode()`, the
500 ms wait on the 24-bit arm. `:74-75`'s `if (IJ.isMacro()) IJ.wait(250)` has no such
conjunct and **is** measured: the `waited` cell is `ge250` on exactly the seven `running`
cases that reach `:74` and `0` everywhere else. One statement out of reach, named, and out of
reach for ij1 under the same flag.

## 7. What is still owed

* **`src.dims` is gated on `rgb3`, four cells, and it is an ADR 0007 consequence.** ij1
  answers the dimension triple through `verifyDimensions` (`ImagePlus.java:1351-1364`), which
  reads `getImageStackSize()` — `0` floored to `1` (`:1249-1257`) — and repairs an emptied
  image's triple to `1,1,1`. PyFiji's three are the plane source's shape, the deletion
  happened on the `Stack` view, and the source still holds three planes: `1,3,1`. `stack` and
  `rawstack` are **not** gated and both agree, because `ImagePlus.stack_size` already carries
  #90's `slices<=0 -> 1` floor — so what is missing is one rule in three properties and not a
  missing measurement. Closing it means letting an emptied stack cache override the plane
  source in `n_channels`/`n_slices`/`n_frames`, which is a change to the centre of the data
  model and owes its own ticket. `composite_converter_survey.GATED` carries the reason beside
  the cells.
* **`ImageWindow.setNextLocation`** — §6. Building it would retire three refusals at once and
  is a change to how `ui/` places a window, not to this class.
* **A composite's blended `getImage()`**, which `docs/wayfinder/image-color-rows.md` §8
  already names and which this row meets from the other side: the composite this command
  builds is shown through the same renderer PyFiji has not got. `composite_image.py` has the
  modes and the LUTs; `ui/canvas.py` draws one plane.
* **`Recorder.scriptMode()`/`recordCall` (`:83-84`)** — the macro Recorder is fog, and it is a
  `recordCall` rather than a `record`, so it emits a line of script and changes nothing.

## 8. What `--compare` costs and what it grades

```
11 specimens, 11 built the same pixels on both sides
967 cells over 48 cases: 967 agree, 0 differ, 4 gated
```

**971 rows in the table, 967 graded, 4 gated** — the four of §7 — across three groups:

| group | cases | rows | what it grades |
|---|--:|--:|---|
| `dispatch` | 11 | 132 | the five predicates `run` reads before it commits, on an untouched specimen |
| `run` | 26 | 780 | the row driven whole — twice per specimen, `macroRunning` apart, and four times for each of the two RGB ones, because `:40` reads the argument |
| `statics` | 11 | 59 | `makeComposite` and the private behind it, #90's, on the same eleven |

The eleven specimens are 6x4 and built from **one arithmetic rule spelled twice** — once in
the `.js` and once in the `.py` — with `env.pixels.<name>` the assertion that the two
spellings agree. `mirror_check` runs before a single graded cell; a specimen landing one
plane over would otherwise read as a disagreement about the row.

Two cells exist because one number could not say what happened: `stack` is
`ImagePlus.getStackSize()`, which floors an empty stack at 1, and `rawstack` is
`getStack().getSize()`, which does not. The pair is what tells the 24-bit arm that consumes
its argument from the one that does not — `srcsize` alone answers `1` for both.
