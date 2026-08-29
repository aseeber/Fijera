# The channel merge, and the hole in the array that moves a position but not a colour

`Image ▸ Color ▸ Merge Channels...` — `ij.plugin.RGBStackMerge`, transcribed whole
([#90](https://github.com/aseeber/PyFiji/issues/90)). The reference is
[`rgb-stack-merge-reference.tsv`](rgb-stack-merge-reference.tsv): **109 rows** measured from
`ij-1.54p.jar` with no Fiji running and no file opened, and **all 2053 cells agree**.

The one call site is `smFRETChannelMapper.run`'s
`RGBStackMerge.mergeChannels(channels, false)`, where `channels` is an `ImagePlus[3]` —
target in red, **null in green**, transformed source in blue. Both doors are built: the
static that call uses, and the seven-Choice dialog behind the menu row.

| | before | after |
| --- | --- | --- |
| `Image ▸ Color` rows a click can run | 0 | **1** |
| reference rows | — | **109** |
| cells agreeing with ij1 | — | **all 2053** |
| rows refusing at `PlugInFilterRunner` | 3 | 3 (unchanged) |
| classes `Filters3D`'s hyperstack arm still waits on | 2 | **1** |

## 1. The row runs, and it is the first `Image ▸ Color` row that does

`RGBStackMerge implements PlugIn`. Its `run(String arg)` is two lines —
`WindowManager.getCurrentImage()` and `mergeStacks()` — so ADR 0008's protocol fits and no
`PlugInFilterRunner` is owed. Same contrast as #88's five filter rows: `Find Maxima...`
(#85), `Save As ▸ Tiff...` (#89) and `Gaussian Blur...` (#87) have their arithmetic built and
their rows still refuse because they are `PlugInFilter`s. `executer.MECHANISM_GAPS` stays at
three entries.

**`run` has no null check**, unlike every other `PlugIn` here, and that is not an oversight
to paper over: `imp` is read by exactly one method (`mergeUsingRGBProjection`, §7), so a
click with nothing open reaches `mergeStacks`' own *"No images are open."* at `:36-38`
rather than `IJ.noImage`. One word apart from the usual message, and a different line.

And the row is driven end to end in the suite rather than only registered — through macro
options, which is the only door a headless test has into a `GenericDialog`. What that
measured is §12, and it is a divergence: a macro click and a mouse click produce **different
pixel formats** from the same two images.

The ticket this closes also **narrows one of #88's refusals from two classes to one.**
`Filters3D.filterHyperstack`'s multi-channel arm needed `ChannelSplitter.split` *and*
`RGBStackMerge.mergeChannels`; the second is now built and asserted, so the refusal names
only the splitter — whose non-RGB branch runs a `HyperStackReducer` per channel, a class
nothing has read. A refusal that goes on citing a class the repo *has* is the failure
`executer.MECHANISM_GAPS`' own docstring warns about, so the narrowing is asserted rather
than merely written: `tests/test_filters3d.py` calls `merge_channels` in the same test that
reads the message.

## 2. The hole moves the position and not the colour

`mergeHyperstacks` compacts the caller's array before it does anything else (`:270-282`):

```java
for (int i=0; i<n; i++) {
    if (images[i]!=null) {
        images2[j] = images[i];                        // :276 — the compacted index
        if (i<defaultColors.length)
            colors[j] = defaultColors[i];              // :277-278 — the ORIGINAL index
        j++;
    }
}
```

One loop, two indices. So `[target, null, source]` produces a **two**-channel image whose
channels are **red and blue** — channel 2 of the result takes `defaultColors[2]`, not
`defaultColors[1]`. That is smFRETanalyzer's own call, and the reference has the pair that
settles it: `[tgt8, null, src8]` and `[tgt8, src8]` have **identical pixels** and differ in
exactly one cell, channel 2's palette digest.

Further along the same rule: `[null, null, tgt8, src8]` is blue and **white**, and
`[tgt8, null, null, src8]` is red and white. A transcription that compacted the colours with
the images would produce a green channel where ij1 produces a blue one — the right
dimensions, the right pixel count, and the wrong picture. That is the failure mode the
`luts` column exists for.

## 3. Fewer than two channels is `null`, and four shapes reach it

`if (channels<2) return null` (`:269`). Not an error, not a one-channel composite, and not
an empty image — a `null`, which a Java caller then dereferences. `Filters3D.java:136` is
such a caller.

Four reference rows: one image, one image beside a hole, two holes, and an empty array. And
nothing is consumed on the way out, because the count happens before the stacks are taken.

## 4. It empties the stacks it was given, and two size getters then lie

With `keep=false` the triple loop does not duplicate the processor; it takes one slice off
the front of each source's stack per plane written:

```java
if (keep) index[c]++;                                  // :306-307
else stacks[c].deleteSlice(1);                         // :308-309
```

So **the merged stack shares the sources' pixel arrays and the sources are left with empty
stacks.** This is the second instance of #88's caution — *a public static can consume the
object you handed it* — and it is sharper than the first, because two ij1 getters go on
answering as if nothing had happened:

```java
public int getStackSize() {                            // ImagePlus.java:1238-1246
    if (stack==null || oneSliceStack) return 1;
    else { int slices = stack.size(); if (slices<=0) slices = 1; return slices; }
}
```

Measured: a **three**-slice source comes back from a merge reporting a stack size of **1**.
Not 0, not 3. `getStack().size()` is the only reading that says 0, and
`getImageStackSize()` has the same clamp at `:1249-1257`.

smFRETanalyzer passes `keep=false`, so after its one call both its target and its
transformed source are in that state. Anything the port does with them afterwards is
working on an image whose stack has been eaten and whose size getter denies it.

**This is why PyFiji's `ImagePlus` now has a stack cache.** ADR 0007 makes `planes` the
store, and a first draft of `image_stack.stack_of` rebuilt the `Stack` view on every call —
which is the obvious thing for an adapter to do and would have made the deletion land on a
throwaway. ij1 caches (`ImagePlus.java:1783`), so the damage sticks to the image; the cache
is one field, both of ij1's assignments clear it, and `stack_size()` consults it exactly
where `getStackSize()` does.

## 5. One coloured channel decides every channel's palette

`allGrayLuts` is a scan over **all** the channels and it gates the colouring of **each**:

```java
boolean allGrayLuts = true;
for (int c=0; c<channels; c++)                                   // :321-327
    if (images[c].getProcessor().isColorLut()) { allGrayLuts = false; break; }
for (int c=0; c<channels; c++) {
    if (c<colors.length && colors[c]!=null && (ignoreLuts||allGrayLuts))
        lut = LUT.createLutFromColor(colors[c]);                 // :332-335
    else
        lut = new LUT(cm, ip.getMin(), ip.getMax());             // :336-337
    ...
}
```

So the palette decision is not per channel at all:

| | channel 1 | channel 2 |
| --- | --- | --- |
| both sources grey | red | green |
| source 1 has a **cyan** LUT | cyan (its own) | **the grey ramp**, not green |

Measured, both rows. One coloured source and *nothing* gets a default colour.

**And `isColorLut` is not `isInvertedLut`, which is the pair that makes the point.** An
inverting grey ramp is grey at every entry, so `isColorLut()` is false, so `allGrayLuts`
stays true, so the channel is **recoloured red and the inversion is lost**. A cyan ramp is
not grey, so it is kept. Two LUT questions that look like one, with opposite answers, and
`ImageProcessor.java:299-319` and `:328-347` are the two different scans.

An RGB source can never turn `allGrayLuts` false: a `ColorProcessor` has a
`DirectColorModel`, so `getIndexColorModel()` is null and `isColorLut` takes its early
`return false`.

**Channels past `defaultColors.length` take the same `else`.** `colors` is
`new Color[channels]` filled only `if (i<defaultColors.length)` (`:277-278`), so channel 8
has no default colour and keeps its source's palette — reachable only through the static
door, since the dialog offers seven Choices. And nine channels drops the display mode from
COMPOSITE to COLOR (`CompositeImage.java:66-67`), which is the only row of the reference
that is not `mode=1`. So `maxChannels` here is 7 and `CompositeImage.MAX_CHANNELS` is 8, and
the difference is observable in two directions.

## 6. The first channel decides the output type and the rest are rescaled

The static door does **no** bit-depth check. That guard is the *row's* (`:153-156`), so a
click refuses a mixed pair and `mergeChannels` accepts it. What happens instead is one line
inside `ImageStack`:

```java
public void addSlice(String sliceLabel, ImageProcessor ip) {
    ip = convertType(ip);                                        // :105
    ...
}
private ImageProcessor convertType(ImageProcessor ip) {
    if (this.bitDepth==0) this.bitDepth = newBitDepth;            // :131-132
    if (this.bitDepth!=newBitDepth) switch (this.bitDepth) {
        case 8: ip=ip.convertToByte(true); break;                 // :135
        ...
```

`new ImageStack(w, h)` has **no** bit depth, so the **first** slice added decides it and
every later slice is converted — *with scaling, through its own display range*. Measured:
an 8-bit-then-16-bit merge is 8-bit and the 16-bit **1000** arrives as **4**, while that
channel's LUT still carries `0:65535`. So the merged image's per-channel display ranges can
describe pixels that no longer exist. Swapping the two arguments swaps which channel is
destroyed, which makes the rule about order rather than about depth.

`add_slice_processor` is a **different method** from the pixels overload, and #88 only
needed the second: `ChannelSplitter.splitRGB` does `addSlice(null, r)` with a `byte[]` and
gets no conversion, while both of `RGBStackMerge`'s stack builders pass a processor and get
one. Two overloads, one name, one conversion between them.

## 7. What is refused, and why each refusal is narrow

Four arms, no two of them the same gap, and each asserted by being *driven* rather than by
being read:

* **`imp.duplicate()`** (`:287`), reached only when the same `ImagePlus` appears twice in
  the array. `isDuplicate` itself is transcribed and asserted on sixteen reference rows —
  it scans `i < index` only, so the **first** occurrence of a repeat is never a duplicate
  and every later one is, and it compares by **identity**, so two images with identical
  pixels are not duplicates of each other. The duplication is `ij.plugin.Duplicator`, which
  is [#94](https://github.com/aseeber/PyFiji/issues/94)'s class.
* **`mergeUsingRGBProjection`** (`:405-422`), reached from the dialog when a source is RGB
  *and* a channel past C3 is filled. It needs `ZProjector.doRGBProjection`, which
  `z_projector` already refuses by name. Two things about it are worth recording anyway,
  because the refusal hides both: **`imp` is the plugin's own field** — the front window,
  not one of the images being merged — so the temporary stack is sized from whatever
  happened to be in front; and it projects **one slice per channel**, so the arm collapses
  a stack to a single RGB plane whatever its depth.
* **`imp2.flatten()`** (`:204`), reached only by `fourOrMoreChannelRGB` on a single plane.
  Flattening a composite needs the channel blend `composite_image`'s docstring already says
  PyFiji has no renderer for, so this is that gap and not a new one.
**A first draft had a fourth refusal here and it was wrong.** `:52-61`'s macro rewrite is
four lines — `str.replace` four times and `macro.set_options` — and the draft refused it on
the grounds that PyFiji had no options rewriter. It has one. The cost of getting that wrong
was not the arm: it was **the whole row**, because macro options are the only door into a
`GenericDialog` without a screen, so refusing them made every path behind the dialog
untestable. A refusal that costs the coverage of everything behind it is worth checking
twice, and §15 is what the row does now that it is driven.

And one arm that *returns* rather than merging: a source that is a **colour-mode composite
hyperstack** gets set to COMPOSITE mode, redrawn, and then `IJ.run("Channels Tool...")` —
a window nothing backs (`:126-133`). The mode change is applied and the refusal says no
merge was done, because that is the whole behaviour of that arm.

## 8. `CompositeConverter.makeComposite`, one call and two answers

The dialog's third dispatch arm calls it at `:192`, and the asymmetry is the finding:

| input | route | result | source afterwards |
| --- | --- | --- | --- |
| 24-bit, one plane | `new CompositeImage(imp, COMPOSITE)` | `3/1/1`, `openAsHyperStack` **false** | **untouched** |
| 24-bit, a stack | `convertRGBToComposite` | `3/z/t`, `openAsHyperStack` **true** | **emptied** |
| anything else | — | `null` | untouched |

Measured, all four rows. The single-plane arm goes through `CompositeImage`'s own
constructor, whose 24-bit split (`CompositeImage.java:52-61`) is an arm
`composite_image.wrap` did **not** have: #43's three call sites all exclude 24-bit by channel
count, and #90 is what made it reachable. It also carries a throw —
`"RGB stacks not supported"` for more than one slice — which is the reference's one `THREW`
row, reached by a two-channel merge whose first channel is RGB.

## 9. `setOpenAsHyperStack` is unconditional, and a one-plane merge is a hyperstack

`imp2.setOpenAsHyperStack(true)` at `:340` has no condition, where `CompositeImage`'s own
constructor sets it only when `channels != stackSize` (`CompositeImage.java:95-96`). So a
two-channel single-plane merge comes back a hyperstack — which a saved ImageJ TIFF then
says out loud, via `FileSaver.getDescriptionString`. True on all thirty-two `merge` rows
that produced an image, and the constructor alone would have left it false.

## 10. Nothing is opened, and no preference is read at all

[`rgb-stack-merge-env.tsv`](rgb-stack-merge-env.tsv) records `ijPrefs` as **empty before and
after**. #87's subject read one preference and #88's used it as a chunk **divisor**; this one
mentions `Prefs` nowhere on any path either door reaches. So the env table's job here is to
say the run never *acquired* an ambient value rather than to record which one it took.

The reach is what makes that non-trivial. #88's rule extends the static-initialiser check to
every class the **specimens** travel through, and these go through `ImageStack.create` →
`NewImage`, whose five static field initialisers are `Prefs.getInt` calls — plus
`ij.CompositeImage`, `ij.process.LUT` and `ij.process.ColorProcessor`. None loads the file,
measured.

**Nothing is *shown* either**, which is a separate promise: `imp.show()` reaches
`WindowManager` and `ImageJ`, so no specimen and no result is ever shown. That is what
confines the reference to the two static doors plus the private decisions reachable by
reflection, and it is why the row's own `mergeStacks()` is measured as the *decisions* it
makes rather than as a click.

One Nashorn edge cost seventeen rows on the first run and is now in `measuring.md`'s list:
**a reflected method whose one parameter is an array needs its varargs box built by hand.**
`INITIAL_NAMES.invoke(merge, titles)` spreads the `String[]` across `invoke`'s varargs, so a
four-title case arrives as four arguments and Java answers
`IllegalArgumentException: wrong number of arguments` — seventeen rows that looked like bugs
in the subject. #88 never met it because both of its reflected methods take scalars.

## 11. `getInitialNames` — seven answers, one state, six surprises

The seven Choice defaults the dialog opens on, and the class's only stateful decision:
`getName(1..7)` runs against **one** `firstChannelName` and **one** `autoFillDisabled`, both
of which channel 1 can set for every later channel. Twenty-two reference rows, and six
behaviours no reading gets right:

* **Both scans run backwards** (`:233`, `:245`), so the *last* matching title wins — and
  which C1 title wins decides what all six other channels may match.
  `[C1-a.tif, C1-b.tif, C2-b.tif]` gives `C1-b.tif` then `C2-b.tif`; taking the first C1
  would have given `C1-a.tif` and then nothing.
* **A C1 title shorter than three characters returns `*None*` and does *not* disable
  autofill** (`:237-238`), because `name` was found and `:255`'s test is on `name==null`.
  `[C1, C2-x]` gives `*None*` then `C2-x`.
* **Exactly three characters is allowed**, and `substring(3)` of `"C1-"` is `""` — which
  `contains` accepts from every title, so an empty `firstChannelName` is a filter that
  matches **everything** rather than nothing.
* **The colour scan is case-sensitive.** `[cells RED, cells GREEN]` finds nothing, and
  channel 1 finding nothing is what sets `autoFillDisabled` for the other six.
* **`index>0` guards `substring(0, index-1)`** (`:249-250`), and it is not only a bounds
  check: a title that *is* the colour word leaves `firstChannelName` **null**, so
  `[red, green, blue]` finds all three where `[cells red, ...]` filters the rest by
  `"cells"`.
* **`colors[3]` is the string `gray`**, which is the dialog's word for a channel whose
  `defaultColors` entry is `Color.white`. One channel, two names, and only the first appears
  in a title.

Also `titles!=null` inside both loops (`:234`, `:247`) is **dead** — `titles.length` was
already dereferenced at the top of each. Transcribed as absent rather than as a Python
`is not None` that can never be false.

## 12. A macro click and a mouse click produce different images

`:55` forces `createComposite = keep = ignoreLuts = false` for a macro run. So the dispatch
at `:183-195` takes its **third** arm rather than its second, and

| door | Create-composite | arm | result |
| --- | --- | --- | --- |
| a mouse click, defaults | **on** (`staticCreateComposite = true`) | `mergeHyperstacks` | an 8-bit **composite** |
| `IJ.run("Merge Channels...", "c1=a c3=b")` | **off**, forced | `mergeStacks` | a 24-bit **RGB image** titled `RGB` |

Same row, same two images, two different pixel formats. Nothing in the reference could have
said so, because the reference never drove the dialog — it is `tests/test_rgb_stack_merge.py`
that measures it, and the macro door is the only one a headless suite has.

Three more things follow from that arm, and two of them are load-bearing:

* **The Choice defaults are the sentinel under a macro** (`macro?none:names[i]`, `:64-70`),
  and that is not decoration: `Macro.getValue(options, label, defaultItem)` returns the
  **default** when the key is absent and `getNextChoiceIndex` leaves the widget on it
  (`GenericDialog.java:1414`). So without the sentinel a macro naming only `c1=` would
  silently *select* whatever `getInitialNames` guessed for the other six from the open
  windows' titles.
* **`Macro.trimKey` is why the four renames exist.** It cuts a label at its first space and
  its first colon (`Macro.java:159-168`), so the Choice `C1 (red):` is keyed **`c1`** — a
  macro naming `red=` would set nothing at all. Which also means C5, C6 and C7 have no
  visible-word spelling: only four of the seven got a rename.
* **The fourth rename reaches the `flatten` refusal**, and that is what makes the refusal
  ordinary rather than exotic. `fourOrMoreChannelRGB` needs Create-composite **off**
  (`:164-169`), which is every macro run — so
  `IJ.run("Merge Channels...", "c1=a c2=b c3=c c4=d")` is a plain macro line that lands on
  `imp2.flatten()`. A click reaches it only by unticking the box.

And `:55` itself is **dead code in ij1**, which the mutation pass is what established: the
three values it writes are only the *defaults* handed to `gd.addCheckbox`, and
`getNextBoolean`'s macro branch reads a bare key's **presence** and never consults a default
(`GenericDialog.java:1348-1350`) — then `:82-84` overwrites all three from the options string
anyway. Since `:55` runs only under a macro, no input can distinguish it from its absence.
Transcribed as ij1 wrote it.

## 13. The residues

* **Slice labels.** `:302` reads `stacks[c].getSliceLabel(...)` and `:305` writes it onto
  the merged slice. ADR 0007 keeps one label per `ImagePlus` and not one per stack slice, so
  the copy has nowhere to land. `test_the_slice_labels_the_merge_copies_have_nowhere_to_land`
  asserts that **no reference row reads a label back**, which is what turns the absence from
  unmeasured into a question a later specimen would raise.
* **Shared pixel arrays.** With `keep=false` the merged stack holds the sources' own arrays
  rather than copies (`:305` passes the processor straight through), so a write to the
  merged image reaches the sources. Unobservable in a digest, and true of PyFiji's
  transcription for the same reason: `stack_of`'s slices are views into the plane source.
* **`imp.close()`.** `:213` closes each consumed source, which in ij1 tears the window down
  and writes `image.loc` back to the preferences file (`ImageWindow.java:458`). PyFiji has
  no `ImagePlus.close`, so `_close` does the part that is expressible — the image leaves the
  window list — and the window teardown is named rather than faked.
* **`fourOrMoreChannelRGB`'s second assignment.** `:171-172` sets `createComposite = true`
  again where the loop at `:164-169` already has. Transcribed as ij1 wrote it, and a mutation
  removing it cannot be observed — `CONTEXT.md`'s thirty-ninth caution is to *name* a
  redundant line rather than assert it.

## 14. The mutation pass, and the five things it changed

**58 mutants, 54 killed, 4 survivors**, all four provably inert (`build/mutate90.py` has
each one's reason — including `:55`, which is dead in ij1). The pass earned its place five
ways rather than by its kill count:

* **Seven reference rows appended.** Five `names` cases and two `merge` cases, each the only
  row that can see one line: the colour scan's direction, the `substring(0, index-1)`
  off-by-one, the `channel==1 &&` in front of `autoFillDisabled`, `autoFillDisabled` being
  read at all, `colors[3]` being `gray`, the `frames>1` title arm, and `addSlice`'s
  first-slice-only range. Without them the reference had 102 rows agreeing with seven wrong
  transcriptions.
* **Five tests**, for lines no reference column reaches: the progress divisor's floor, the
  `C1-` prefix's hyphen, `setProcessor` clearing the stack cache, the sentinel Choice default
  under a macro, and the fourth of the four renames.
* **One redundancy removed.** `image_stack.set_stack` cleared the cache and so did
  `ImagePlus.set_stack`; the mutant on the first survived, which is what a second copy of one
  rule looks like. The line is gone and ij1's own home for it took the mutant.
* **One docstring corrected.** `add_slice_processor` claimed the first slice's range is where
  a merged image's display range comes from. It is not — that comes off the channel-1 LUT,
  which `set_channel_lut` writes — and the surviving mutant is what said so.
* **One refusal reclassified.** The `gray=` rename's test landed on `flatten`, which is how
  §12's third bullet — *"the fourth rename reaches the `flatten` refusal"* — came to be
  written: the refusal did not move, what it costs did.

## 15. Verification

`python -m pytest` **2558 passed**. `tools/rgb_stack_merge_survey.py --compare` at **109
rows / 2053 cells, all agreeing, 0 not answerable**. The four neighbouring references
(#86, #87, #88, #89) re-run and still agree cell for cell, which is what says the code
`filters3d` gave up to `color_processor` and `rgb_stack_merge` moved without changing.
All check tools exit 0. `build/mutate90.py --verify` reports `clean`. `IJ_Prefs.txt` is
byte-identical (`7156fe2837fcb0b651db96e59072aa59`) across all four `jjs` launches, and the
committed reference came back byte-identical from the last of them — which is what says the
final edits to the script were to its prose and not to its measurements.
