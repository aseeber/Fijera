# `Image ▸ Stacks ▸ Tools  ▸ Concatenate...` — what ij1 1.54p actually does

`ij.plugin.Concatenator`, measured before a line of
[`src/pyfiji/ij1/concatenator.py`](../../src/pyfiji/ij1/concatenator.py) was written.
[#91](https://github.com/aseeber/PyFiji/issues/91).

- **Reference:** [`concatenator-reference.tsv`](concatenator-reference.tsv) — 123 rows,
  35 columns, 8 groups. 117 `OK`, 5 `NULL`, 1 `THREW`.
- **Environment:** [`concatenator-env.tsv`](concatenator-env.tsv) — `ijPrefs` empty
  **before and after**, `Recorder.scriptMode()` false, no ImageJ instance.
- **Generator:** [`tools/concatenator_reference.js`](../../tools/concatenator_reference.js)
  under the bundled JRE's `jjs`, with **no Fiji running and no file opened**
  ([`measuring.md`](../agents/measuring.md) §3).
- **Diff:** `python tools/concatenator_survey.py --compare` — 3295 cells, all agreeing.

The double space in the menu path is the install's own, not a typo;
`command-inventory.tsv` measured it.

## 1. The ticket asked about slice order. The answer is also about slice *count*

`smFRETSpotFinder.run` concatenates the overlap mask and the background mask, saves the
result as `_spotf_masks.tif`, and `smFRETAnalyzer.loadMasks` reads slice 1 and slice 2 back
out **by index**. Slice order is load-bearing, and it is what a reading of `concat` would
have got right.

What a reading would have missed is `createHypervol`'s last four lines:

```java
if (im4D) {
    imp.setDimensions(1, stackSize, imp.getStackSize()/stackSize);   // :201
    imp.setOpenAsHyperStack(true);                                   // :202
}
```

`im4D`'s field initialiser is **true** (`:28`) and nothing on the programmatic path
changes it. `stackSize` is the **first** image's slice count, so two single planes give
`setDimensions(1, 1, 2)`: the mask file is a **two-frame hyperstack whose `getNSlices()` is
1**.

So an index into the stack finds both masks, and `getNSlices()` says there is one. Which of
those `loadMasks` relies on is [#83](https://github.com/aseeber/PyFiji/issues/83)'s
decision, not this ticket's — but the fact belongs on the record either way, because a port
that answered `1/2/1` would look right on the pixels and write a different TIFF header.

`setIm5D(false)` is the only door to the `else`, and it gives `1/2/1` with the same pixels —
four reference rows, and the pair is what makes the hyperstack a decision rather than an
artefact of the layout.

**And a macro gets the `else` for free.** `Macro.trimKey` keys `Open as 4D_image` as
**`open`** (`Macro.java:159-168`), and `getNextBoolean`'s macro branch reads a bare key's
presence and never a default — so a macro that does not say `open` clears `im4D` and gets a
plain z-stack where a click's default gives a hyperstack. #90 found the same shape in
`RGBStackMerge` (a macro gets a flat RGB image where a click gets a composite): **two
neighbouring rows where the door decides the pixel format**, and in neither case could the
reference say so, because it never drove the dialog.

## 2. Two paths, and they disagree about everything they share

`concatenate` dispatches on the **first** image alone (`:120`):

    imp0.isComposite() || imp0.getNChannels()>1   ->  concatenateHyperstacks
    otherwise                                    ->  createHypervol

|                          | `createHypervol`            | `concatenateHyperstacks`      |
| ------------------------ | --------------------------- | ----------------------------- |
| sources' stacks          | **emptied** (`:218`)        | untouched                     |
| the sources themselves   | `hide()` (`:187`)           | `close()` (`:310`)            |
| what `keep` decides      | copy **or** a repeat copies | copy only                     |
| two 3-slice stacks       | `1/3/2`                     | `1/6/1`                       |
| two single planes        | `1/1/2`, hyperstack **true**| `1/1/2`, hyperstack **false** |
| calibration              | the first image's, always   | only if every source agrees   |
| `Number of Stacks` etc.  | three properties written    | none                          |
| a wrong-type source      | omitted, with a log line    | `IJ.error` and a **null**     |

`concatenateHyperstacks` is documented **"Obsolete"** in ij1's own source (`:228`) and is
still the method half the dispatch reaches. The direct call reaches shapes `concatenate`
cannot send it — two single planes, whose `slices>1` is false, so they join along **t** and
come back `1/1/2` with `openAsHyperStack` **false**: the same dimensions the other path
produces and a different answer about them.

The emptying is the **third instance** of #88's caution and #90's sharper form of it:
`getStackSize()` answers **1** for an emptied stack, because `if (slices<=0) slices = 1`
(`ImagePlus.java:1243`). A three-slice source goes 3 → 1 and `getStack().size()` is the only
reading that says 0.

`hide()` and `close()` are not two spellings of one thing. `hide` reads the overlay, closes
the window and puts it back (`ImagePlus.java:463-467`); `close` does not. So an overlay
survives the plain path and not the hyperstack one.

## 3. One array, two indices — the mirror of #90's

```java
IJ.log("Omitting " + imageTitles[i] + " - image type not matched");   // :176 — original
imageTitles[count] = currentImp.getTitle();                          // :184 — compacted
```

`imageTitles` was sized `ims.length` and filled in order by `concatenate` (`:108-116`), so an
omitted image leaves a **stale tail**. `[msk1, s16, msk2]` reports

    Image Titles = overlap mask|background mask|background mask

and the third entry is the one nobody overwrote. #90's `mergeHyperstacks` has the same shape
with the indices the other way round — compacted images, **original** colours — so one
menu apart there are two loops walking two indices over one array, each getting a different
half of it wrong.

**And the omit happens *after* the shape has been decided.** `unequalSizes` is computed and
applied for every non-null image (`:172-174`) and only then does the type check `continue`
(`:175-178`), so a three-slice stack of the wrong type clears `im4D` and contributes no
pixels. The result is one slice long and is not a hyperstack — a shape decided by an image
that was omitted.

`getType()` and not `getBitDepth()` is what `:175` compares, so an 8-bit image with an
indexed colour LUT (`COLOR_256`) does not match a plain 8-bit one (`GRAY8`): two types of one
depth, and the mismatch is silent apart from the log line.

## 4. `isDuplicated` scans forward. #90's scans back

```java
if (index >= length - 1) return false;
for (int i = index + 1; i < length; i++)
    if (imp == images[i]) return true;
```

`[a, a, a]` answers **true, true, false** — so the *first* occurrence is duplicated and the
**last** is the one whose slices get eaten. `RGBStackMerge.isDuplicate` scans `i < index` and
answers false, true, true on the same array. Two private predicates of one name in two
neighbouring classes, with opposite answers; fifteen reference rows here and sixteen there.

`index >= length - 1` is an early false rather than an optimisation, and `==` is reference
identity — so two images with identical pixels are not duplicates of each other.

## 5. `findMaxDimensions` ignores an image of the wrong type

```java
if (first) { dataType = currentImp.getType(); first = false; }
if (currentImp.getType() != dataType) continue;                       // :483-484
```

So a **bigger** second image of another type does not enlarge the canvas, and a bigger
*first* one does, because it is the one that sets `dataType`. Measured both ways:
`[msk1, s16]` answers `5x4` where `s16` is 7x6, and `[s16, msk1]` answers `7x6`.

Both fields start at 0, so an empty array answers `0x0` — unreachable through `concatenate`,
which throws on `images[0]` first.

## 6. Two paddings for one situation, one call apart

`concat` centres a smaller slice into the canvas:

```java
ip2 = ip.createProcessor(maxWidth, maxHeight);
ip2.insert(ip, (maxWidth-ip.getWidth())/2, (maxHeight-ip.getHeight())/2);   // :222
```

`ImageStack.addSlice(String, ImageProcessor)` would have pasted at the **origin**
(`ImageStack.java:110-113`) for the same mismatch. The reference's `(0, 0, 0)` probe is what
separates them: 0 for the centred insert, the slice's own value for the other. Java's integer
division truncates, so a difference of 3 offsets by 1 and a difference of 1 offsets by 0 —
the pad then lands entirely on the right and bottom.

**The label is read before the swap** (`:213` against `:220-223`), so a padded slice keeps
the label of what went into it: `[big8, stk3]` comes back `~|one|two|three`.

That assertion is why `image_stack.Stack` grew a label store at all. #90 named the absence at
`mergeHyperstacks`' loop because nothing in its reference read a label back; #91's does, in
two columns, so the store is here now and `mergeHyperstacks`' copy lands — provably inert for
all 109 of #90's rows, whose specimens carry none.

## 7. The display-range line is a pixel edit on an RGB result

`:199` is `imp.getProcessor().setMinAndMax(min, max)` — the **processor's** method, one level
below `ImagePlus.setDisplayRange`. On every other type that sets a display window. On a
`ColorProcessor` it builds a 256-entry table and applies it, and `applyTable` writes

```java
pixels[i] = 0xff000000 + (r<<16) + (g<<8) + b;      // ColorProcessor.java:638
```

so **slice 1's alpha bytes are forced opaque** and every later slice keeps whatever it had.
This is the one row where PyFiji and ij1 first disagreed, and the asymmetry between the
slices is what named the cause: the *front* processor, not the concatenation.

The table itself is the identity at 0..255 — `(int)(256.0*i/255)` is `i` for every `i < 255`
and 256 for 255, which the clamp brings back — and 0..255 is the only range this path arrives
with, since that is what a `ColorProcessor` reports. So the alpha force is the whole of the
effect here, and the arithmetic is transcribed anyway because a caller with its own range
would see a real stretch.

> **A wider divergence this ticket found and did not take on.**
> `ImagePlus.setDisplayRange` (`ImagePlus.java:3117-3120`) is `ip.setMinAndMax(min, max)`, so
> **every** deliberate range set on an RGB image in ij1 rewrites its pixels, and PyFiji's
> `set_display_range` only stores. #55 read the first two lines of
> `ColorProcessor.setMinAndMax` — its `(int)` truncation is `eight-bit-conversion.md`'s third
> rounding rule — and the table application below them was never transcribed. The DICOM and
> canvas references would have to be re-measured to close it, so #91 confines the edit to
> `createHypervol`'s own line and names the rest here.

## 8. `copyLuts` usually does nothing, and that decides the display mode

```java
if (!imp.isComposite() || imp.getNChannels()!=channels) return;      // :604-605
```

`concatenateHyperstacks` reads the source's mode at `:297-300` and then calls `copyLuts`
(`:301`) — and a plain multi-channel first image gives `mode = 0`, which the
`CompositeImage` constructor clamps to **COLOR** (`:45-46`) while `setMode` would have
refused it silently (`:518-519`). Two spellings of one validation with opposite answers.
`copyLuts` then declines to change it, because the source is not a composite.

So the display mode and the palettes of the result come from `images[0]` and nobody else, and
the **reverse order of the same pair of specimens** is what says so: `cmp8+cmp8b` comes back
COMPOSITE with custom LUTs, `cmp8b+cmp8` comes back COMPOSITE without them, and `mc8+cmp8`
comes back COLOR.

**An unranged colour LUT answers `0/0`.** ij1's `LUT.min`/`max` are plain `double`s with no
flag beside them (`LUT.java:11`): `ImageProcessor.setLut` reads `min!=0.0||max!=0.0` as *"a
range was set"* (`:1113-1119`) while `getDisplayRangeMin` returns the raw field (`:3133`). So
a composite whose channel 1 came from `createLutFromColor` reports 0/0 rather than the pixel
type's default — measured on the source specimen as well as on the concatenation, and the two
rows it moved are what made `lut_from_color` stop spelling "unset" as `None`.

## 9. The item-listener wiring is omitted, and a first draft refused it

`:372-380` registers the plugin as an `ItemListener` on every `Choice` and on the first
`Checkbox`, and `itemStateChanged` (`:434-464`) maintains two states: with All-open ticked,
every Choice is selected in order and **disabled**; otherwise, every Choice after a
`-- None --` is forced to `-- None --` and disabled. PyFiji's `GenericDialog` exposes no
widget objects — the Qt layer owns those — so a first draft refused the arm by name.

That would have been wrong, and reading the loop the block feeds is what settled it:

* with `all_windows` true the read loop **ignores the Choices entirely** and uses `i`
  (`:398-399`), so what they were forced to show is never read;
* without it, the loop **breaks at the first `-- None --`** (`:405`), so a Choice after one is
  never read either — forced to None or not.

The listener is therefore cosmetic **by construction**, and the honest transcription is to
omit it and say why. #90's lesson generalised: there, a refusal would have cost the coverage
of everything behind it; here it would have cost the click path for a difference nothing can
observe. Check what a refusal actually protects before writing it.

`itemStateChanged` is still a raiser, so a future `GenericDialog.get_choices` has somewhere
to land and anything that does reach it says so loudly. It is the module's only one.

## 10. Two doors called `run`, and one of them changes the shape

`Concatenator.run()` — the no-argument overload at `:55-60` — calls `createHypervol`
**directly**, so it skips the dispatch at `:120` entirely: a multi-channel or composite first
image comes back as a plain z-stack through this door and as a composite through
`concatenate`. It also skips `keep = keepIms`, `batch = true`, the `Recorder` block and the
`Info` copy. Nothing in the ij1 tree calls it — it is an API for other plugins — which is why
the divergence has never been anybody's bug.

The six static `run(...)` overloads at `:63-96` all pass `keep = false`, so **no static door
can keep its sources**. `smFRETSpotFinder` does not use them and arrives at the same place
through `concatenate(imp1, imp2, false)`.

`macro` is seeded from the *argument* (`:45`), not from the options string, and ij1's own
docstring at `:43` says why: *"Optional string argument sets the name dialog boxes if called
from another plugin"*. So a plugin that passes any argument gets the no-listener path even
under a click, and `showDialog` then **ORs** in the options test (`:319`) — a false can become
true and a true cannot become false.

## 11. Two more small ones

**The array door has no minimum-of-two guard.** That is `showDialog`'s (`:412-415`), so
`concatenate([imp], false)` produces a one-slice stack, re-cut `1/1/1` and flagged a
hyperstack, while a click that selects one image is told to *"Please select at least 2
images"*.

**`Stacks Properties` counts null against empty.** `createHypervol` puts every source's
`getProperties()` into the result's array (`:183`, `:197`), and ij1's `properties` field is
null until the first `setProperty` — so a source nobody gave a property leaves a **null**
slot. `setProperty(key, null)` allocates *before* it tests (`ImagePlus.java:1665-1668`), so
setting `Info` to null is how an image acquires an **empty** map, which is a third state the
array can hold. The reference records the array's length and its non-null count for exactly
that.

**An empty array throws**, at `imp0 = images[0]` (`:119`) with nothing guarding it — the
reference's one `THREW` row. And `imp0 != null` at `:130` is dead code, because the titles
loop returned for every null.

## 12. What the instrument needed

**`IJ.log` writes nowhere under `jjs`, and the Log is a column of this reference.**
`createHypervol` reports an image it omitted with `IJ.log` and nothing else (`:176-177`) — the
returned stack simply has one slice fewer, which is `measuring.md` §1's *"the Log is a column
of the reference, not a diagnostic"* exactly. But `IJ.log` short-circuits when
`logPanel==null && ij==null` (`IJ.java:554-561`), and `IJ.getLog()` additionally requires
`ij!=null` (`:620`). So the private static `IJ.logPanel` is given a bare `ij.text.TextPanel`
by reflection and read back directly. Without it, the `Omitting …` rows would have been
indistinguishable from the rows that concatenated everything.

Three collaborators this reference reaches that a source reading would not warn about, all
harmless with no window: `ImagePlus.hide()` (three lines when `win==null`), `ImagePlus.close()`
(which touches `WindowManager` but loads no preference), and `Recorder.scriptMode()` (a bare
static read, measured **false**).

## 13. What the mutation pass asked for

`build/mutate91.py` (gitignored), three runs: **55 mutants, 39 killed, 16 survived**, then
**60/55/5** after the survivors were worked, then **61 mutants, 56 killed, 5 survived** once
the two retargeted strings applied. Recording what it earned rather than the count, because a
pass that only counts kills has not been read:

* **Five reference rows and two more specimens.** `inv8` (an inverting LUT) and `inf8b` (a
  second `Info` carrier) plus two rows for the new stack's colour model, one for
  `propertyArr[count]`'s compaction, one for the dispatch asking `images[0]` alone, and one
  `hyper` row for `:244-245` clearing `concatSlices` before `:246-248` reads it.
* **One column widened and one added.** `stacksprops` records *which* slots are filled and not
  merely how many — the compacted write leaves the hole at the end and the original-index
  write leaves it in the middle, which the same count cannot separate — and `palette` records
  the result's front colour model.
* **Ten tests**, for lines no reference column can reach: `hide` against `close` through the
  window list (two survivors at once), the `NullPointerException` a non-empty plugin argument
  reaches, the sentinel's `break`, the dialog's minimum of two, `setSliceLabel`'s silent
  guard, `setMode`'s silent refusal, the hyperstack path's empty properties map, the compacted
  property slots, the omit log's invariant, and `copyLuts` leaving the front palette alone.
* **One line removed.** `copy_luts` assigned `imp.color_model` on a guess; ij1's `copyLuts`
  does not touch `ip` at all, and the `palette` column is what said so.
* **And one line of ij1's shown to be dead.** `new ImageStack(maxWidth, maxHeight, cm)`'s third
  argument (`:165`) is overwritten by the first `addSlice(String, ImageProcessor)`'s
  `if (nSlices==0) cm = ip.getColorModel()` (`ImageStack.java:115-116`), and every stack here
  gets a slice. It happens to be the *same* palette, because the first slice comes from the
  same image — so the argument is redundant in ij1 too. Kept because ij1 wrote it, which is
  `CONTEXT.md`'s thirty-ninth caution and the second time a pass here has found a dead line in
  a *plugin* rather than in a helper.

The four other survivors are inert with a proof rather than a gap: the omit log always reads
an entry the compaction has not reached yet (`count <= i`, always); `index >= length - 1` is a
pure optimisation because the loop it skips is empty at that index; `is` against `==` is the
same test while `ImagePlus` defines no `__eq__`; and `keep`'s copy at `:281-282` cannot be
observed through `image_stack.image_of`, which goes through `volume()` and **copies** where
ij1 aliases — ADR 0007's array model, named at the line.

**And the pass cost three comment edits and one red test.** Three comments were made in a
target file while a pass was running and were silently reverted when the harness wrote each
original back; and a full suite run *concurrent* with a pass came back one test red, because
it imported a module with a mutant live in it. The harness's header says nothing may **edit** a
target while it runs — the same sentence has to cover reading them, which means the suite and
the pass cannot overlap either. Re-run alone, green.

## 14. Verification

- `python -m pytest` — the whole suite green.
- `python tools/concatenator_survey.py --compare` — **123 rows, 3295 cells, all agreeing, 0
  not answerable.**
- The five neighbouring references re-run and still agree cell for cell: `image_calculator`
  (1170 rows), `tiff_writer`, `gaussian_blur` (546), `filters3d` (734), `rgb_stack_merge`
  (109).
- `IJ_Prefs.txt` byte-identical (`7156fe2837fcb0b651db96e59072aa59`) across every `jjs`
  launch, and identical to `build/IJ_Prefs.91.bak`.
