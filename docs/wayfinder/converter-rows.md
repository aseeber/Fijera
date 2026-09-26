# The seven remaining rows of `Image ▸ Type`, and why five of them cost a guard

Findings for [#365](https://github.com/aseeber/PyFiji/issues/365), which discharged
`ij.plugin.Converter`'s last seven backlog rows. Read
[`eight-bit-conversion.md`](eight-bit-conversion.md) (#29/#59, the `8-bit` row) and
[`thirty-two-bit-conversion.md`](thirty-two-bit-conversion.md) (#92, the `32-bit` row) for the
two that already worked.

**No Fiji launch, no `jjs`, and no reference taken.** Every figure below is read off
`docs/wayfinder/command-effects.tsv`, which was already committed, or off the pinned 1.54p
source at `build/ij1src/ImageJ-1.54p/`. The two conversions were graded against the effect
reference's own `img.px` digests and every one of the four reproduced on the first run;
one display range on one specimen took a correction, and it is in §6.

## 1. The one measurement that decided the whole ticket

ADR 0014's two specimens are **both stacks and neither is RGB** — an 8-bit 64×64×17 and a
16-bit 96×64×16 ([`command-effects.md`](command-effects.md) §*The two specimens*). Three
consequences, and together they are the ticket:

1. Every one of `Image ▸ Type`'s nine rows is measured on `Converter.convert`'s
   `stack != null` side (`Converter.java:59-93`). The single-image side below it
   (`:94-127`) is on no cell's path.
2. Five of the nine labels reach a `StackConverter` method whose **first statement** is
   `if (type!=ImagePlus.COLOR_RGB) throw new IllegalArgumentException(...)`. Neither
   specimen is RGB, so all five throw, `Converter.convert:132-140` catches and shows the
   *Supported Conversions* list, and the cell is identical on both passes.
3. The remaining two convert on both passes and differ, which is what `specimen-dependent`
   means.

So the ticket's real cost was two conversions, not seven — and the five refusals were
already graded, because a refusal *is* an observable.

| label | tier | outcome | what the measured path reaches |
| --- | --- | --- | --- |
| `16-bit` | specimen-dependent | OK | `StackConverter.convertToGray16` (`:74-75`) |
| `RGB Color` | specimen-dependent | OK | `StackConverter.convertToRGB` (`:78-79`) |
| `RGB Stack` | invariant | THREW | `convertToRGBHyperstack`'s guard (`:264-265`) |
| `HSB Stack` | invariant | THREW | `convertToHSBHyperstack`'s guard (`:272-273`) |
| `HSB (32-bit)` | invariant | THREW | `convertToHSB32Hyperstack`'s guard (`:305-306`) |
| `Lab Stack` | invariant | THREW | `convertToLabHyperstack`, **both** guards (`:337-340`) |
| `8-bit Color` | invariant | THREW | `convertToIndexedColor`'s guard (`:346-347`) |

## 2. Ten cells, one distinct value

`command-effects.tsv:149` and `:151-154` — five labels × two specimens — carry **one**
after-side between them:

```
wins=Results|Log; log=Converter: Supported Conversions: \n   \n 8-bit -> 16-bit* \n ...;
undo=0; img.roi=none; img.thr=none; threw=java.lang.RuntimeException: Macro canceled
```

`tests/test_converter_rows.py::test_the_five_refusing_cells_are_one_cell` asserts that
identity from the table's side, because it is the premise everything else in that section
rests on.

**`command_survey.observable` cannot serialise this cell**, and that is a property rather
than a gap: `wins` and `log` are outside `PRODUCED`'s 29 keys and `threw` is outside
`OBSERVABLE_KEYS`' 42 altogether, so it raises `Unmeasured` instead of comparing whatever it
recognised. Three assertions replace it, and between them they account for every term:

* `undo`, `img.roi` and `img.thr` through `observable`, which answers
  `undo=0; img.roi=none; img.thr=none`;
* the recorded `log=` **value**, rebuilt from `converter.SUPPORTED_CONVERSIONS` — the
  240-character cap and the `[\r\n]+` → `" \n "` collapse of `command_effects.js:1597-1602`,
  over `IJ.error`'s redirect arm at `IJ.java:846`. It matches byte for byte, **including the
  three spaces** in `: \n   \n `, which is what a `\n` + space + `\n` run collapses to and
  what #92 already found from the other end;
* `macro.aborted()`, which is the `threw=` term: `IJ.error("Converter", …)` aborts because
  its title is non-null and contains neither *Open* nor *Reader* (`IJ.java:843-853`), and
  `Converter.convert:138` writes the flag a second time.

**`img.thr=none` is not the conversion's**, and it is the term that makes these cells more
than *nothing happened*: `Converter.convert:51-52` resets the threshold before dispatching,
so it fires on a row that converts nothing.

## 3. The two conversions, and what the cells pinned

`16-bit`, `command-effects.tsv:147`:

| | specimen a (8-bit) | specimen b (16-bit) |
| --- | --- | --- |
| `img.bd` | `8>16` | not in the diff |
| `img.px` | `d3ad2131>0c35d71b` | `95e1f19c` unchanged |
| `img.dmin`/`img.dmax` | **absent** | absent |

Specimen b returns at `StackConverter.java:126-127` having converted nothing, which is the
whole of the tier: one pass converts and the other does not.

**The absent display range on specimen a is a measurement, not a silence.**
`scale = type==GRAY32 && ImageConverter.getDoScaling()` (`:146`) — so an 8-bit source
**never** scales, whatever *Scale when converting* says, and `convertByteToShort` ignores the
flag it is handed (`TypeConverter.java:159-165`). The 0..255 the specimen came in with is the
0..255 its 16-bit pixels reach.

`RGB Color`, `command-effects.tsv:150`: `img.bd=8>24` and `16>24`, `img.lut=256:f3a25aa9>direct`,
`img.dmin=60000>0` and `img.dmax=65535>255` on the 16-bit pass, and two different pixel
digests (`ce611caa`, `93f05101`).

**It is one of two rows of the submenu whose method cannot throw.** `ImageConverter.convertToRGB`
early-returns on `getBitDepth()==24` and refuses nothing, because
`TypeConverter.convertToRGB` has an arm for all four types (`:248-255`). The other is
`8-bit`, whose four-way ladder *looks* like a guard and is not: `convertToGray8`'s final
`else` at `:46-49` builds a `ColorProcessor` from the displayed image and converts, and the
four arms are exhaustive over ij1's five image types. So `8-bit` and `RGB Color` are the two
rows of `Image ▸ Type` that cannot reach the *Supported Conversions* dialog — and the list
that dialog prints agrees, offering `-> 8-bit (grayscale)` and `-> RGB Color` from every
source it names.

**Neither of the two depends on the contaminated `doScaling` static**, which is why they were
gradeable at all. `command-effects.md` records that `8-bit`'s 16-bit cell moved
`e7290977 → 1bffa7ef` between references because `Edit ▸ Options ▸ Conversions...` ran fifteen
rows earlier with every box unticked. `16-bit`'s `scale` conjoins `type==GRAY32` and is false
for both specimens; `convertToRGB` hard-codes `doScaling=true` (`ImageProcessor.java:2500`).
Both rows were driven under **both** settings and all four cells agree with themselves.

## 4. What is still absent, and the partition of it

Thirteen arms sit below a type guard -- nine in `ImageConverter` and four in
`StackConverter` -- and every one of them is reached **only by an RGB input**. No cell of
`command-effects.tsv` has one, and neither `convert-reference.tsv` nor
`convert32-reference.tsv` has an RGB source — so building them would mean committing pixels
no instrument in this repository can grade.

| arm | what it needs | backs a menu row? |
| --- | --- | --- |
| ~~`StackConverter.convertToRGBHyperstack:266`~~ **built** | `ij.plugin.CompositeConverter.run` | **yes**, and it landed — `Image ▸ Color ▸ Make Composite`, [#357](https://github.com/aseeber/PyFiji/issues/357), so this arm is a call rather than a refusal |
| `StackConverter.convertToRGB:230` | `ij.plugin.RGBStackConverter` | **yes** — `Image ▸ Color ▸ Stack to RGB` |
| `ImageConverter.convertToHSB`, `convertToHSB32`, `StackConverter`'s two hyperstack arms | `ColorProcessor.getHSBStack`/`getHSB32Stack`, i.e. `java.awt.Color.RGBtoHSB` | no |
| `ImageConverter.convertToLab`, `convertLabToRGB`, `Converter.convert:69-71` | `ij.process.ColorSpaceConverter` (483 lines) | no |
| `ImageConverter.convertRGBtoIndexedColor`, `StackConverter.convertToIndexedColor` | `ij.process.MedianCut` (527 lines) + `setTypeToColor256` | no |
| `ImageConverter.convertRGBStackToRGB`, `convertHSBToRGB`, `convertHSB32ToRGB` | `ImagePlus.setImage(Image)` + `killStack` | no |
| `Converter.run:20-24`, `convertCompositeToRGBStack` | `RGBStackConverter`, `ChannelSplitter.split`, `setDisplayMode` | partly |

Two of the seven mechanisms back a menu row and will land with it. **`MedianCut` and
`ColorSpaceConverter` back no row at all** — `command-effects.tsv` files neither — so those
two are library work no row ticket will ever be handed, which is worth writing down because
the queue cannot express it.

### What changed about reachability, and the sentence that would have been wrong

The plausible claim is *"before this ticket nothing in `Image ▸ Type` produced an RGB image,
so these arms were unreachable"* — and it is **false**. `File ▸ Open Samples` has seven
colour rows and has had them since [#43](https://github.com/aseeber/PyFiji/issues/43):
`Clown`, `Leaf`, `Nile Bend`, `Embryos` and `Cardio (RGB DICOM)` at one slice, `Fly Brain`
at 57 and `First-instar brain (6.3MB)` at 56, every one recording `img.bd=24` in
`command-effects.tsv`. So both the single-image and the stack sides of every arm above were
already reachable from a click.

**What changed is the answer.** Before #365 a click on an RGB image reached
`Converter.convert`'s two catch-all raises, which named the *branch* —
`Converter.convert's single-image 'HSB Stack' branch (Converter.java:100-122)` — and told a
reader nothing about what was missing. Each arm now names its own mechanism, and
`tests/test_converter_rows.py` §7 asserts that per arm.

`RGB Color` adds one thing to that and it is worth stating narrowly: **a route with no
download.** Those seven sample rows fetch over the network (`ij1/url_opener.py`,
`File ▸ Open Samples ▸ Cache Sample Images `), so on a machine with no cached samples the
arms were unreachable in practice, and `RGB Color` on any stack now reaches them. That is why
§7 drives them through `RGB Color` rather than through `Clown`: the test needs no network and
no fixture.

## 5. `convertToLabHyperstack` is the one refusing row with nothing left to name

`StackConverter.java:336-341`:

```java
public void convertToLabHyperstack() {
    if (type!=ImagePlus.COLOR_RGB)
        throw new IllegalArgumentException("RGB stack required");
    if (imp!=null)
        throw new IllegalArgumentException("Stacks currently not supported");
}
```

`imp` is the field the constructor assigned at `:16`, so the second test is
**unconditionally true**. `Image ▸ Type ▸ Lab Stack` on a stack therefore always throws, RGB
or not, and ij1's own message says why: *Stacks currently not supported*. Both raises are
transcribed in ij1's order even though the first cannot change the outcome, because
reproducing only the unconditional one would give an RGB stack and an 8-bit stack the same
string where ij1 gives them different ones — and `tools/convert32_survey.py` reads exactly
that column.

## 6. Eight readings the source gave up that a menu could not

* **The stack pseudo-types are decided by a string.** `ImageStack.isRGB`/`isHSB`/`isHSB32`/
  `isLab` (`:360-377`) all test **slice 1's label** — `"Red"`, `"Hue"`, `"L*"` — which is why
  `convertToRGBStack` writes `"Red"`/`"Green"`/`"Blue"` and `getHSBStack` writes
  `"Hue"`/`"Saturation"`/`"Brightness"`. A converter that produced the right pixels under no
  label would make `Converter.convert:60-71`'s four reassembly branches unreachable for the
  image it had just built. `isLab` has **no bit-depth test** where the two HSB predicates do.
* **`Converter.run`'s first statement is a property delete, and it runs before every guard.**
  `:17-18` clears `LUT.nameKey` for `RGB Color` ahead of the composite branches and ahead of
  `imp.lock()`, so a click on a locked image clears `CurrentLUT` and converts nothing. `:129-130`
  is the same statement again after the conversion; the pair is not redundant, and the first
  is the one a failed lock leaves behind. `ij1/lut.py`'s `NAME_KEY` had been added one ticket
  earlier, by #372, for the palette rows.
* **The old collapse of `run`'s composite branches over-refused.** PyFiji raised for any
  composite asked for `RGB Color` or `RGB Stack`; ij1's `:19` excludes a stack already
  labelled `Red`/`Hue`/`L*`, and `:25` wants `nChannels>1 && nChannels==stackSize`. A
  composite failing either condition falls through to `imp.lock()` and converts normally.
* **`int type = imp.getType()` at `:42` is never read**, in either branch — and the four
  `stack.isX()` tests just below it look like its readers and are not.
* **`8-bit Color` decides a colour count it never uses.** `getNumber` returns 256 immediately
  for any non-`COLOR_RGB` image (`:176-177`) — no widget — and the caller hands that 256 to a
  method whose own first statement throws. The cell carries no `dlg=` term on either
  specimen, which is the measurement that says the *MedianCut* dialog never appeared.
* **`8-bit Color` is also the one label whose timing excludes its own dialog.** `:120`
  re-reads `System.currentTimeMillis()` after `getNumber()` returns, so the `IJ.showTime` at
  `:143` reports the quantisation alone.
* **ADR 0007 costs `RGB Color` one assignment, and it is the only cell term that did not
  reproduce on the first run.** `:256`'s `setStack` hands `ImageStack.getProcessor` a
  `ColorProcessor`, and that method's range install is guarded on
  `!(ip instanceof ColorProcessor)` (`ImageStack.java:329-330`) — so what arrives is
  `ColorProcessor.java:18`'s `int min=0, max=255` field initialiser and not the stack's pair.
  PyFiji keeps the range on the image's `Lut`, so the 16-bit specimen's 60000..65535 survived
  the swap and `img.dmin`/`img.dmax` came back wrong while `img.px` was already right. The
  fix is `image_converter._reset_byte_range`, which existed for `ByteProcessor.java:20`'s
  identical pair. **The same guard is why the loop must not set a range on an already-RGB
  source**: `image_processor.set_min_and_max` refuses `COLOR_RGB` — correctly, because
  `ColorProcessor.setMinAndMax` rescales the *pixels* — and `RGB Color` on the RGB stack it
  has just produced comes straight back through this method, because
  `StackConverter.convertToRGB` has no `getBitDepth()==24` early return the way
  `ImageConverter.convertToRGB:193-194` does.
* **Four labels reset Undo rather than never taking it.** `:105`, `:108`, `:111`, `:114` call
  `Undo.reset()` two lines after `Undo.setup` — ij1's comment being *"Reversible; no need for
  Undo"* — and `RGB Color`, which is no more reversible, does not. `converter.py`'s docstring
  used to record those four resets as unreachable because the arms raised before them; they
  are reachable now, because the reset comes first.

## 7. Two claims elsewhere in the tree that this ticket's changes falsified

Both were found by a standing instrument rather than by reading, which is the argument for
having them.

**`menus.py`'s check-mark docstring**, caught by `tools/claim_audit.py`. It said the stack
pseudo-types *"need `ImageStack.isRGB`/`isHSB`/`isLab`/`isHSB32`, which read slice labels
PyFiji's `PlaneSource` does not carry"*. Two things had moved out from under that: #91 gave
`image_stack.Stack` a `labels` list, and this ticket added the four predicates. So
`Menus.updateMenus`'s four lines (`Menus.java:1249-1259`) are transcribed now. What is still
true is narrower and it is about a **producer**: all four answer false for every stack PyFiji
can make, because the only writers of those labels are absent.

**`image_converter.convert_and_calibrate`'s `"16-bit"` refusal**, which no instrument caught
and which building `convertToGray16` made obviously stale. It read *"`convertToGray16` is not
built, which is the only caller that passes `'16-bit'`"* — a sentence about a **caller**, so
it stopped being true the moment that caller landed — and it named
`TypeConverter.convertByteToShort`/`convertFloatToShort` as the absence when both had existed
since #86. Nothing had to be built to retire it. *A refusal whose sentence is about a caller
rather than about a missing method goes stale silently, because the thing it points at is not
what a reader would check.*

**And three more of that shape are still in the tree, deliberately.**
`image_converter.convert_to_gray8` and `convert_and_calibrate` refuse three arms by naming
`TypeConverter.convertFloatToByte (TypeConverter.java:76)` — a method
`type_converter.convert_float_to_byte` has fully transcribed since #86. Those are scope
decisions wearing an absence's clothes: they belong to `Image ▸ Type ▸ 8-bit` on a 32-bit
image, no cell of `command-effects.tsv` reaches them (both specimens are 8- and 16-bit), and
`convert-reference.tsv` covers 16→8 only. Retiring them without a reference would be replacing
a wrong sentence with an unmeasured conversion, so they are recorded here instead.

## 8. What the counts did

| pin | before | after | where |
| --- | --- | --- | --- |
| `BACKLOG_ROWS` | 269 | 262 | `tests/test_menus.py` |
| `BACKLOG_GROUPS` | 63 | 61 | both `Image ▸ Type` groups empty at once |
| `TICKETS` / `TICKETS_BY_CLASS` | 87 / 64 | 86 / 63 | `TICKETS_BY_SUBMENU` held at 23 |
| `UNBUILT_ARMS` | 13 | 6 | `converter` leaves the bucket; `options` is the last key |
| `REFUSING_DEFS` | 154 | 167 | `tools/port_barrier.py`, and `WHOLE_BODY_REFUSALS` **held** |
| `TRIAGE_CEILING` | 55 | 56 | `tools/claim_audit.py`, `waits on #N` 10 → 11 |
| README's running rows | 153 | 160 | read off `--pane pyfiji` |

**`BACKLOG_GROUPS` falling by two is the first time it has in the entries recorded beside the
pin**, and it is ADR 0014's ticket unit earning its keep: `ij.plugin.Converter` is the whole of `Image ▸ Type`'s backlog at *both*
tiers, and a spanning class is keyed by the class precisely so the two groups fall together.
As two submenu tickets these seven rows could not have been taken separately — the five
refusals and the two conversions are the same `switch` in the same method, and five of them
are refusals *because* the two specimens are the ones they are.

**`WHOLE_BODY_REFUSALS` holding at 39 across fourteen new refusing defs is the reading worth
carrying off this table.** Every one of the fourteen opens with ij1's own type guard, so
none is a `def` that is an address. A rise in `REFUSING_DEFS` with the whole-body count still
is what a class transcribed guard-first looks like — the opposite of the shape #372 added,
where `_open_text_lut` is a whole body and moved both.
