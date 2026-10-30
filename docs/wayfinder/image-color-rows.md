# `Image > Color`'s six remaining rows, and the three that were measured doing nothing

[6 unbuilt rows in Image > Color, all at the invariant
tier](https://github.com/aseeber/PyFiji/issues/335). One submenu at one tier is ADR 0014's
ticket unit, and this is the **fourth** submenu ticket, after
[#351](https://github.com/aseeber/PyFiji/issues/351)'s `Process > Binary`,
[#321](https://github.com/aseeber/PyFiji/issues/321)'s `Plugins > Utilities` and
[#331](https://github.com/aseeber/PyFiji/issues/331)'s `File > Import`. #351's four rows
were all one class's; #321's eight were eight classes, #331's seven were seven, and these
six are six. ADR 0014:156-159 is why the last three look like that: *at the invariant tier
the class is scattered and the submenu is the only coherent unit*.

> **Three of the six rows were measured doing nothing but reaching a type guard**, because
> neither of ADR 0014's specimens is multichannel, RGB, or a 2-or-3-slice stack. So half of
> this submenu's remaining evidence is three error messages, and the three rows it grades
> are the three this ticket could build.

| row | class | first absence | verdict | mechanism |
|---|---|---|---|---|
| `Split Channels` | `ij.plugin.ChannelSplitter` | none on the measured arm | **runs** | — |
| `Arrange Channels...` | `ij.plugin.ChannelArranger` | none on the measured arm | **runs** | — |
| `Stack to RGB` | `ij.plugin.RGBStackConverter` | none on the measured arm | **runs** | — |
| `Channels Tool...` | `ij.plugin.frame.Channels` | `super("Channels")`, `:53` | refuses | a non-image top-level window |
| `Color Picker...` | `ij.plugin.frame.ColorPicker` | `super("CP")`, `:25` | refuses | a non-image top-level window |
| `Show LUT` | `ij.plugin.filter.LutViewer` | `g.drawString("0", …)`, `:116` | refuses | Java2D's antialiased coverage |

**Six rows, three built, three refusals, and one new mechanism name.** Read the figures off
`.venv/Scripts/python.exe tools/command_survey.py --pane mechanism`; the table above is what
each row's own module declares, and `tests/test_image_color_rows.py` derives the tally from
the registry rather than from this file.

## 1. The specimens decide the ticket, and the class line counts do not

`docs/wayfinder/command-effects.tsv:166`, `:168` and `:171` are three `THREW` cells with one
line of log each and both specimens agreeing:

| row | what the reference recorded, on `a` and on `b` |
|---|---|
| `Split Channels` | `Split Channels: Multichannel image required` |
| `Arrange Channels...` | `Channel Arranger: Image must have more than one channel` |
| `Stack to RGB` | `(Fiji Is Just) ImageJ: A 2 or 3 image stack, or a HyperStack, required` |

ADR 0014's specimens are `64x64x17:8bit` and `96x64x16:16bit`, both plain z-stacks: one
channel, not composite, not RGB, and 17 or 16 slices. Every one of those three guards is a
test the specimens fail, so the recorded click stops in the first four statements of each
class and the 152, 353 and 291 lines underneath are graded by nothing at all.

**This is [#365](https://github.com/aseeber/PyFiji/issues/365)'s finding a second time**, on
a different submenu and a different set of classes — there, five of `Image > Type`'s seven
rows were measured reaching a type guard for the same reason. Two tickets is enough to say
what the shape is: it is a property of the **specimen set** and not of any submenu, and any
ticket whose rows want a kind of image ADR 0014 does not have will read the same way.

The consequence for pricing is the one worth carrying forward. A ticket author reading class
sizes would have put `ij.plugin.frame.ColorPicker` (414 lines) and
`ij.plugin.ChannelArranger` (353) at the top of the cost list and `ij.plugin.filter.LutViewer`
(129 plus a 47-line window class) at the bottom. The measured order is the other way up:
the 414-line class is a `PlugInDialog` that refuses at statement one, and the 129-line one
draws every pixel of its own output with Java2D, which is the one thing in this submenu no
amount of transcription reaches.

## 2. What "built" means for a row whose measured click is an error

`executer.is_built` asks what the *recorded* click does, and `gel_analyzer.BUILT_LABELS`
states the rule: *"what puts a label here is that the click `command-effects.tsv` recorded
completes"*. All three of the built rows have a reachable arm that raises:

* `Split Channels` refuses inside `split`'s non-RGB branch, on `ij.plugin.HyperStackReducer`;
* `Arrange Channels...` refuses at its `GenericDialog`'s `ThumbnailsCanvas` panel;
* `Stack to RGB` refuses on a `CompositeImage`'s blended `getImage()`.

None of the three is a `MENU_GAPS` entry and none costs the mechanism vocabulary a name,
because a mechanism is what a *row* waits on and none of these rows is waiting: each is
answered, and it is one of its own arms that is not. `gel_analyzer`'s `Select First Lane` is
the precedent (*"refuses on the are-the-lanes-horizontal arm and is still built"*), and
`commands.MENU_ROWS`' `Open...` and `Image...` are the older pair.

`tools/port_barrier.py`'s `WHOLE_BODY_REFUSALS` pin is where the difference is visible from
the other side: three of this ticket's seven new raises are inside a `def` that does work
first, and four are a `def` that *is* the raise.

## 3. `Stack to RGB`'s three arms converge on one absent pair

This is the finding that made a 291-line class the cheapest of the three to answer.
`RGBStackConverter.run` (`:17-49`) forks three ways after its guards, and two of the three
end at the **same call**:

    composite                  compositeToRGB    -> a CompositeImage's blended getImage()
    GRAY16                     sixteenBitsToRGB  -> ImageConverter.convertRGBStackToRGB  (:248)
    GRAY8, 2 or 3 slices       the else arm      -> ImageConverter.convertRGBStackToRGB  (:45)

`ij1/image_converter.py` has refused `convertRGBStackToRGB` since #59 — its body is
`ColorProcessor.setRGB` of three byte planes and then `ImagePlus.setImage(Image)` and
`ImagePlus.killStack`, neither of which ADR 0007's plane source has a door for — so two of
the three arms are waiting on something this ticket's own file does not own. The 16-bit arm's
work is transcribed anyway (a crop to the ROI and a scaled `convertToByte` per slice,
`:238-243`), because it is arithmetic and it is the only arm of this row that can change the
image's dimensions.

The composite arm is the one with an absence of its own, and it has it twice: both
`compositeImageToRGB` (`:180`) and `convertHyperstack` (`:148`) build a `ColorProcessor` out
of `imp.getImage()` — the pixels a composite *displays* once its channels have been mixed
through their LUTs. `ij1/image_plus.display_image` is the single-plane form and
`ij1/composite_image.py` holds the modes and the per-channel LUTs; the mix is what neither
has.

## 4. `Show LUT`'s oracle is a digest of a drawing, not of a transform

`command-effects.tsv:173` records a third image appearing on both specimens:
`img.title=Look-Up Table`, `img.w=326`, `img.h=188`, `img.bd=24`, `img.px=2c623b95`. Every
other row in this submenu is graded by a message, a window title or an unmoved image; this
one is graded by the bytes of a picture.

The picture is drawn entirely with `java.awt.Graphics2D` (`LutViewer.java:49-119`) — a frame,
256 `drawLine` steps per channel, `LookUpTable.drawColorBar`, and three `SansSerif` 12
`drawString`s with `KEY_TEXT_ANTIALIASING` on. **PyFiji has the drawing API and not the
pixels**: `pyfiji/painter.py` is `java.awt.Graphics` narrowed to what reproducing ij1's chrome
needs, and `ui/painter.py` satisfies it through Qt, where the oracle is a screenshot. So the
mechanism is named for the rasterisation and not for the interface, which is #290's rule —
*a mechanism is named for what a row waits on* — applied to a case where naming the class
would price a seam this project built.

> **CORRECTION ([#622](https://github.com/aseeber/PyFiji/issues/622)): the paragraph above
> prices a `Graphics2D` and the row needs a `drawString`.** It is right that Qt is the
> wrong adapter and wrong that the whole picture is out of reach, because it never asked
> which hints `LutViewer` sets. `:50` sets **one** — `KEY_TEXT_ANTIALIASING`, in the
> greyscale `VALUE_TEXT_ANTIALIAS_ON` arm — so `KEY_ANTIALIASING` keeps Java2D's own
> `VALUE_ANTIALIAS_OFF`, and `docs/wayfinder/flatten-reference.tsv`'s `java2d` group
> measures **all eleven** primitives at two colours in that arm, the slanted `drawLine`s
> included. There is a third adapter, `pyfiji/raster_painter.py`, which writes pixels
> rather than widgets and is graded against those rasters; `ij1/lut_viewer.py` now draws
> the frame, the 255 polyline segments and `ij1/lut.draw_color_bar` through it and stops at
> `:116`.
>
> What is left is three glyphs — `0`, `255`, `255` in SansSerif PLAIN 12, black on white —
> and `ij1/glyph_pixels.txt` is **not** their table: its antialiased arm is
> `VALUE_TEXT_ANTIALIAS_LCD_HRGB` (`Java2.java:26`), a different rasteriser, which is why
> that asset needs a per-pixel three-channel mode and why `flatten-reference.tsv`'s 32
> `drawString` colours are every one of them a grey. The row therefore re-files onto
> `Java2D's antialiased coverage` — `Calibration Bar...`'s name — and
> `java.awt.Graphics2D's own rasterisation` leaves the vocabulary with **no label
> running**, the first entry to do so. §6b is what is left and what a future headful round
> has to add.

`mechanism_reach.SITES` points at `ij.LookUpTable.drawColorBar`, and that site is
**deliberately narrower than its mechanism**: it is the one method on the path that ij1
itself writes and that takes a `Graphics`, and `grep -rn drawColorBar ij/` finds exactly two
lines in the pinned tree — the declaration and this row's single call. That is why the name
went into `mechanism_reach.NARROW` on the same commit, as its fifth and narrowest member.

**It left that tuple with [#445](https://github.com/aseeber/PyFiji/issues/445), and nothing
about this row moved.** `Image ▸ Stacks ▸ Label...` reaches the same rasteriser through
`ImageProcessor.getStringWidth` and `ImageProcessor.drawString` — ij1's own methods, and
therefore nodes the walk can point at where the paragraph above says `Show LUT`'s are not —
so the site set went from one member to three and the mechanism stopped being narrow. The
under-reporting this section records was real and was about the *site*; the membership it
justified was about the *name*, and the two came apart the first time a second row arrived.

**And the whole set went with the name at #622, three nodes for three reasons.**
`drawColorBar` is **built** — `ij1/lut.draw_color_bar`, `LookUpTable.java:82-94` drawn
through the raster painter. `getStringWidth` and `drawString` had been built since
[#563](https://github.com/aseeber/PyFiji/issues/563) landed the glyph atlas and were still
seeded here for the 59 tickets between: `mechanism_reach --check` asks whether a site is
*reachable* and never whether it is still *missing*, so an authored site set can keep
naming a method that stopped being an absence. The row's new entry seeds on
`LutViewer.scaledX`, which is the degenerate case — the statement it really stops at is
`java.awt.Graphics2D.drawString`, and that has no ij1 node at all.

**One half of the row is derivable without the pixels and it checks.** `imageWidth = width +
2*xMargin` and `imageHeight = height + 3*yMargin` over `256`, `35`, `128` and `20` give
326x188, which is what the running Fiji recorded. `lut_viewer.IMAGE_WIDTH` and
`IMAGE_HEIGHT` are written as that arithmetic and
`test_the_derived_frame_is_the_one_the_reference_measured` joins the two sides.

## 5. Two windows, one mechanism, and neither window is named after its row

`ij.plugin.frame.Channels` and `ij.plugin.frame.ColorPicker` both extend
`ij.plugin.frame.PlugInDialog`, whose constructor is the site
*a non-image top-level window* has named since #321. Each class's `run` is its constructor
and each constructor's first statement is `super(...)`, so both refusals are at statement
one and both add nothing to the vocabulary.

The pair is worth reading for one detail a census would get wrong: **a row's label and its
window's title are different facts.** `Channels Tool...` opens a window called `Channels`
and `Color Picker...` opens one called `CP` (`ColorPicker.java:25`), which is why
`command-effects.tsv:170` and `:176` read `dlg=Channels[Channels]` and `dlg=ColorPicker[CP]`
— `class[title]`, agreeing twice for one row and differing twice for the other.
`ij1/memory_monitor.py` found the same thing (`Monitor Memory...` opening `Memory`), and
`Show LUT` is a third instance one line further on: its window is titled `Look-Up Table`.

Both rows' tiers were argued over and both are `invariant` now.
`run_order_tiers.SETTLED` records each as *"read as the singleton dialog and measured as the
dismisser's poll"* — the specimen-dependence #163 saw here was the reference's own sampling
and not these classes.

## 6. What the six cost, and the three numbers that disagree about it

* **The destination moves by six**, which is what `destination_check.py 335` asks: no row of
  the ticket is `NotBuilt` or `an unbuilt arm` any more.
* **The backlog moves by three**, 255 to 252, because a `NeedsMechanism` row stays in the
  backlog by #147's precedent — it is the *mechanism* queue's number now and it turns green
  the day that mechanism lands.
* **The mechanism queue moves by three**, 75 to 78, and by one *name*, 28 to 29.

The gap between the first two numbers is three, which is #331's exactly — it discharged
seven and moved four — and nowhere near #321's seven, where all but one of eight rows
refused. The reason is not the classes: it is that `Image > Color` is half windows and
pictures and half arithmetic, and only the arithmetic half was ever this ticket's to
build.

## 6c. Both bills paid, and one of the two readings was wrong ([#629](https://github.com/aseeber/PyFiji/issues/629))

`Show LUT` **runs**. `command-effects.tsv:173`'s `img.px=2c623b95` is reproduced on both
specimens, the row opens its window, and `tools/lut_picture_reference.js` hashes the same
picture to the same digest in a JVM with no Fiji in it. §6b below is what #622 left and is
kept as written, because one of its two paragraphs was right and the other was not.

**The glyphs: right, and the sample was the wrong one to add a `0` to.** The bill was a
greyscale coverage table and `tools/glyph_grey_reference.js` measured it — every code point
32..255 at `glyph_pixels.txt`'s five sizes in both styles, written to
`src/pyfiji/ij1/glyph_pixels_grey.txt`. Three things came out of that round that the
paragraph below could not have predicted:

* **The two hint settings are one rasteriser**, measured: `LutViewer.java:50`'s explicit
  `VALUE_TEXT_ANTIALIAS_ON` and `ImagePlus.flatten`'s deferring default under
  `KEY_ANTIALIASING` ON give **0 differing pixels of 1,658,880**. So one table serves both
  rows, which is what #622 predicted and what nothing had measured.
* **The LCD hint is only LCD on an opaque surface.** `SurfaceData.canRenderLCDText` requires
  `Transparency.OPAQUE`, so on a `TYPE_INT_ARGB` image Java2D falls back to the greyscale
  renderer without saying so — 0 differing pixels against `VALUE_TEXT_ANTIALIAS_ON` there
  and 47,230 on a `TYPE_INT_RGB`. `ImagePlus.flatten:3231` makes exactly a `TYPE_INT_ARGB`,
  so **no overlay element drawn through flatten can be sub-pixel text whatever hint its own
  code sets**, and `glyph_pixels.txt` is unreachable from there.
* **The blend is a formula and not the obvious one.** `MUL8(fg, a) + MUL8(bg, 255 - a)` with
  `MUL8(x,y) = (x*y + 127) / 255` — two independent roundings added, not a rounded
  interpolation. Four candidate rules were evaluated over 35,389,440 cells and each of the
  four is out by one somewhere; `fonts.grey_blend` is the one that is not.

**Column 325: wrong, and the committed cell is what said so.** `CREATED_IMAGE_PIXEL` read
the `createImage` raster as opaque black off the JDK. It is **grey 237**:
`OffScreenImage`'s constructor ends in `initBackground()`, which fills the raster with the
*component's background colour*, and the component is the `ij.ImageJ` frame — whose
background is a public static of that class, measured `Color[r=237,g=237,b=237]`. The
reading stopped one method short of the one that fills.

Three independent things agree on 237 and none of them is the constant: the jjs reference's
digest is the cell's; a brute-force search over all 256 greys for the one that turns this
port's picture into that digest returns exactly one; and **`tools/java_text_ref.js:44` reads
`var BG = new Color(237, 237, 237);   // ImageJ.backgroundColor`**.

> **The third one is this tree's own answer, written down and unread for the whole time the
> wrong sentence stood.** A reference script written for a different ticket had the number
> *and* the field it comes from, in a comment, on one line — and §6b below quotes that very
> file's 237 as a property of the *sample* rather than as the thing `createImage` returns.
> The old reading did not look for an answer the repo might already hold; it walked the JDK
> from `Component.createImage` and stopped at the allocation, one method above the one that
> fills.

> **The lesson is the one #622 wrote one level up and did not apply here.** That ticket's
> finding was *before pricing a drawing as unreachable, ask which hints the caller sets*. A
> reading that walks a JDK call chain and stops at the allocation has the same shape as a
> reading that stops at `KEY_ANTIALIASING`: it is a chain followed until it looks finished.
> `OffScreenImage.initBackground` is one method past where the old sentence stopped, and the
> committed digest had been able to say so for the whole time the sentence stood.

## 6b. What `Show LUT` still owes, measured ([#622](https://github.com/aseeber/PyFiji/issues/622))

Of the 61,288 pixels `command-effects.tsv:173` digests, two sets are not derived and the
rest are. The point of writing them down as *two* is that only one of them is the mechanism.

**The glyphs.** Three strings, at pen positions the arithmetic gives exactly: `"0"` at
`(31, 177)`, `"255"` at `(281, 177)` and `"255"` at `(7, 24)` — `:116-118` with `guiScale`
1 — all black on the white `:53` laid down, in SansSerif PLAIN 12. Their coverage needs a
greyscale `VALUE_TEXT_ANTIALIAS_ON` measurement, and this tree has exactly one:
`docs/wayfinder/text-java2d-grey-12.png`, written by `tools/java_text_ref.js`. It draws
`512x512 pixels; 8-bit; 256K` over a `(237,237,237)` background. Two of the three
characters this row needs are in that sample — `2` and `5` — and **`0` is not**, which is
the single fact that makes the reference unusable here rather than merely inconvenient. A
headful round that adds a `0` to that sample at a white background, or a greyscale arm to
`tools/glyph_pixels_reference.js`'s grid, is the whole remaining bill.

**Column 325.** `:53` is `fillRect(-1, 0, imageWidth, imageHeight)` — 326 columns of white
starting one pixel left of the origin — so the last column is never painted and keeps
whatever `IJ.getInstance().createImage` handed over. `lut_viewer.CREATED_IMAGE_PIXEL` reads
that as opaque black off the JDK (`WComponentPeer.createImage` →
`Win32GraphicsConfig.createAcceleratedImage` → a zero-filled `OffScreenImage`) and says so;
it is 188 pixels nobody here has driven, and it is a *reading* beside a *measurement*. Any
round that re-takes the glyphs can settle it in the same launch by dumping the raster
before the fill.

Everything else checks against the arithmetic and is asserted pixel by pixel in
`tests/test_image_color_rows.py` §5b: the frame's `x=35..292` at `y=19`, the colour bar's
entry *i* at `x=36+i` with the box's own edges at 35 and 292 and its top edge overwriting
the bar's first row, and the polyline's 256 points at `(36+i, 147 - round((i-0.5)/2))` —
one pixel per LUT entry, two entries to a row, 128 rows for 256 entries.

## 7. Two things this ticket moved that were not its rows

**`ChannelSplitter.splitRGB` went home.** `ij1/filters3d.py` had held that static since #88
on the stated ground that *"it is the only piece of that class anything uses"*, and that
ground expired the moment `ij1/channel_splitter.py` existed. It is
`channel_splitter.split_rgb_stack` now — named for the *stack* overload, because
`ChannelSplitter` has two `splitRGB` and a Python module cannot. #90 made the same trade for
`ColorProcessor.getRGB`/`setRGB` and `RGBStackMerge.mergeStacks`; this is its fourth
instance, and `test_the_split_moved_out_of_filters3d_and_the_arithmetic_did_not` asserts both
halves — that the second spelling is gone, and that what replaced it produces what it did.

**Four refusals in three other files moved one call down.** Building a class retires every
sentence that named it, which is #388's rule, and this ticket's two built collaborators
(`ChannelSplitter.split` and `ij.plugin.RGBStackConverter`) were named by four:

| file | said | says |
|---|---|---|
| `ij1/filters3d.py` | `ChannelSplitter.split` | `ij.plugin.HyperStackReducer` |
| `ij1/binner.py` | `ChannelSplitter.split` | `ij.plugin.HyperStackReducer` |
| `ij1/converter.py` | `ij.plugin.RGBStackConverter` (291 untranscribed lines) | *nothing* — the arm is a call now |
| `ij1/stack_converter.py` | `RGBStackConverter.convertToRGB` (291 untranscribed lines) | *nothing* — the arm is a call now |

`docs/wayfinder/smfret-calls.md` carried the first of those sentences too and is corrected in
the same commit. `tools/claim_audit.py` caught that one and none of the other three, which is
its own documented boundary: it reads committed **prose** and the other three were refusal
strings in code.

## 8. What is not done

* **`ij.plugin.HyperStackReducer`** now has three callers waiting on it —
  `filters3d.filter_hyperstack`, `binner`'s z-bin arm and `channel_splitter.split`'s non-RGB
  branch — and no file of this tree holds any part of it. It is a class with no menu row, so
  no row ticket will ever be handed it; it is library work, in the shape
  `ij.process.MedianCut` and `ij.process.ColorSpaceConverter` are already in.
* **A composite's blended `getImage()`**, which is `Stack to RGB`'s composite arm and is also
  what `Image > Color > Make Composite` ([#357](https://github.com/aseeber/PyFiji/issues/357))
  meets from the other side. `composite_image.py` has the modes and the LUTs. **#357 landed
  and this bullet did not close**: that row builds the composite and shows it, and what is
  still absent is the renderer that blends it — `docs/wayfinder/composite-converter-rows.md`
  §7 says the same thing from the row's side.
* **`GenericDialog.addPanel`**, which `Arrange Channels...` wants for a `Canvas` that paints
  one 100-pixel icon per channel and reorders them under the pointer. ~~Nothing else in the
  backlog asks for it today.~~ **Corrected by
  [#371](https://github.com/aseeber/PyFiji/issues/371)**, which built this submenu's one
  specimen-dependent row: `Edit LUT...` asks for it **twice** — once at `LUT_Editor.java:59`
  for its 192×192 swatch grid, and once at `ColorChooser.java:45`, because
  `ij.gui.ColorChooser.getColor` reaches the same call and is what a click on a swatch opens.
  `docs/wayfinder/lut-editor-rows.md` §4. The sentence was true of the backlog *as this ticket
  computed it* and stopped being true the first time a row below the invariant tier was read,
  which is the general hazard: **a claim about what nothing else needs is a claim about every
  row nobody has opened yet.**
* **`ij.gui.ImageWindow.setNextLocation`**, named by `rgb_stack_converter.convert_to_rgb`'s
  `win!=null` half. `ij1/image_window.py` has `next_location`, which is the cascade this
  would override. **A third call site as of #357**, and the first that is a menu row:
  `CompositeConverter.run` reaches the same static twice, at `:33` and `:72-73`, on the half
  a window makes reachable. Building it would retire three refusals at once.
* **`src/pyfiji/ij1/__init__.py`'s prose census names fewer than half the package**, and
  this ticket adds six modules to the half it does not name — all six, with no exception of
  `raw`'s kind. Derived with `import-rows.md` §8's own one-liner rather than counted:

  ```bash
  .venv/Scripts/python.exe -c "import io,pathlib; init=io.open('src/pyfiji/ij1/__init__.py',encoding='utf-8').read(); mods=[p.stem for p in pathlib.Path('src/pyfiji/ij1').glob('*.py') if p.stem!='__init__']; print(len(mods), sum(m not in init for m in mods))"
  ```

  It answered **130 modules, 68 unnamed** on the commit that landed this ticket, against
  #331's 123 and 61 — seven modules arrived in between and seven of them went unnamed, so
  the named half has not grown at all since that reading. Twelve landings have now moved the
  figure and not the census.
  [#351](https://github.com/aseeber/PyFiji/issues/351) ruled that adding a line per ticket
  would hide the lapse rather than fix it, so it wants its own ticket — and this is the
  third iteration in a row to say so.
