# The calibrated arm: a branch in `Image ▸ Type` that only a row in `Edit ▸ Options` can reach

Findings from [#224](https://github.com/aseeber/PyFiji/issues/224), which built
`Edit ▸ Options ▸ Conversions...` and discharged the shortfall that stood at
`image_converter.py`'s `Prefs.calibrateConversions` branch.

**Read every count off the instruments, not off this file.** The population is
`docs/wayfinder/calibrate-reference.tsv` and the tally is
`.venv/Scripts/python.exe tools/calibrate_survey.py --compare`. The numbers this document
does spell are ones it is *about*; every one of them was wrong in a first draft, because the
ticket added two specimens after the prose was written and prose does not move on its own.
That is `CONTEXT.md`'s hundred-and-first caution arriving on schedule, and §6 below is what
it cost.

## 1. The shape of the thing

`ImageConverter.convertToGray8` has two arms and the committed reference for that row covers
one of them:

```java
if (type==ImagePlus.GRAY16 || type==ImagePlus.GRAY32) {
    if (Prefs.calibrateConversions) {                                  // :31
        if (type==ImagePlus.GRAY16 && imp.getCalibration().calibrated())
            convertToGray32();                                         // :32-33
        convertAndCalibrate(imp,"8-bit");                              // :34
    } else {
        imp.setProcessor(null, ip.convertToByte(doScaling));           // :36
        imp.setCalibration(imp.getCalibration());                      // :37
    }
    record();                                                          // :39
}
```

`Prefs.calibrateConversions` **cannot be true at startup** — its load is commented out at
`Prefs.java:600` and its save at `:633` — so `docs/wayfinder/convert-reference.tsv` (#59),
taken against a running Fiji, measures the `else` arm on every one of its rows and the `if`
on none. That is not a coverage gap in that table; it is a second subject its own
preconditions exclude. Hence a reference of its own.

The field is reachable inside a session, and `Options.java:187` — the *Calibrate* checkbox —
is the only thing in ij1's user interface that assigns it. So **a row in `Edit ▸ Options` is
the missing half of a conversion in `Image ▸ Type`**, which is why this ticket built the row
it did rather than the smallest one in the submenu.

## 2. Five things measured, and four changed what got built

`tools/calibrate_reference.js` runs under `jjs` against `ij-1.54p.jar` — no Fiji launch, no
lock, about a second.

### 2.1 The two-point fit is the closed form, bit for bit

`convertAndCalibrate` fits a straight line through exactly two points and installs the result
as a calibration (`:105-114`). A two-point least-squares line *ought* to be the line through
the points — but ij1's `CurveFitter` is a simplex minimiser with a linear fast path, and
whether it lands on the closed form to the last bit is a measurement.

It does, on every case of the `fit` group: nine `(min2, max2)` pairs — including the
degenerate `min2 == max2`, a negative interval and a signed 16-bit span — crossed with both
values of `maxRange`, every parameter recorded as `Double.doubleToRawLongBits` beside the
closed form computed in the same JVM.

**So PyFiji owes no `CurveFitter`.** `image_converter.straight_line_through` is one division,
and a mechanism ticket that would otherwise have blocked this one does not exist.

### 2.2 `StackStatistics` is the raw extremes — but only after the line above it

The stack arm takes its scaling range from `new StackStatistics(imp)` (`:92`) rather than
from `resetMinAndMax`. `StackStatistics` reports **calibrated** values, so on a calibrated
specimen it answers something that is not a pixel at all — and `:91` disables the density
calibration one line earlier.

The `stats` group asks both doors, and the pair is the finding: undisabled, the calibrated
specimens disagree with a raw scan; disabled, every specimen agrees with it. A reference with
only the first door would have said `StackStatistics` was untranscribable; one with only the
second would have pinned a claim that is true of the code by accident. **Both are
committed**, and `tests/test_calibrate.py` asserts the disagreeing half too.

### 2.3 …and it restricts to the selection, which is a refusal

`StackStatistics.sum16BitHistograms` (`StackStatistics.java:255-263`) reads `imp.getRoi()`
and sets it on each slice before taking the histogram. So a selection changes the scaling
range, and a whole-plane scan is simply wrong.

**No menu row can reach that**, because `Converter.convert` deletes the ROI at
`Converter.java:50` before converting and restores it at `:141-142`. The population is the
`public static` door alone — which ADR 0020's hosted code can take — so `_stack_extremes`
**refuses** rather than guessing.

**And the first specimen that tried to measure this could not tell.** `st16`'s minimum is its
background and its maximum fills a whole slice, so every rectangle contains both and the ROI
and no-ROI rows came back byte-identical. Read at face value that says *the selection does
not matter*, which is the opposite of the truth. `stroi16` puts 100 and 60000 in opposite
corners of every slice with a flat interior; with a 2×1 rectangle at (1,1) the pixels, the
display range **and both calibration coefficients** all move.

### 2.4 The stack arm is reachable, and not from where the ticket said

#224 was written expecting `convertAndCalibrate`'s `stackSize>1` arm to be reachable only
from `convertToGray16`. It is not: **`StackConverter.convertToGray8` carries its own copy of
the same branch** at `StackConverter.java:45-50` and calls straight back into
`ImageConverter`. `ImageConverter.convertToGray8` returns to `StackConverter` at `:25-28`,
before its own copy of the test, so the arm is reached through the *stack* class and nowhere
else on the 8-bit path.

**The reference said so before the source was read.** `st16`'s two rows differ, and a stack
that returned early could not have moved.

### 2.5 A second writer of `doScaling`, from a different menu

`convertAndCalibrate` opens with `setDoScaling(true)` (`:80`), so a **conversion** leaves the
static changed for every row after it.

`docs/wayfinder/static-writers.tsv` holds **one** row for `Conversions...` —
`ImageConverter.doScaling`, written at `Options.java:186` — and that is the same field. So
this is not a fifth write beside four; it is a **second writer of the one write the census
has**, reached from `Image ▸ Type` rather than from `Edit ▸ Options`. The census's population
is writes made by `Edit ▸ Options` rows, so its shape is *"which option rows escape"* where
the question is *"which rows escape"*, and one writer of its own subject sits in a different
submenu. Left as a note on [#223](https://github.com/aseeber/PyFiji/issues/223), whose ledger
it belongs to.

The `scale` group is what witnesses it, and it exists because of a mistake worth recording:
every row of the table started `doScaling` at `true`, so both `scaling_*` columns read `true`
everywhere and the table could not see `:80` at all. Starting *every* row at `false` fixes
that and breaks something worse — the else arm passes `doScaling` straight into
`convertToByte`, so the control arm would silently become the **unscaled** conversion and
every "the flag moved the pixels" comparison would be measuring two changes at once. Two rows
start `false`; the rest start at ij1's own startup value.

## 3. What the flag moves, and what it moves that a digest cannot see

Every 16- and 32-bit specimen differs between the two arms. **Half of them differ in their
pixels and the rest do not**, and the distinction is the useful part — a specimen's display
range has to be narrower than its data before `:86`'s reset can change anything:

| specimen | pixels move? | why |
| --- | --- | --- |
| `b16` | no | its display range already **is** its data range, so `:86`'s reset is a no-op |
| `b16r` | **yes** | display 500..3000, data 1000..65535 — the reset changes the divisor |
| `s16` | no | calibrated, so `:32-33` detours through `convertToGray32`; PyFiji refuses |
| `cal16`, `stcal16` | **yes** | likewise calibrated, and the detour changes the pixels |
| `f32` | no | already 32-bit and already autoscaled |
| `f32r` | **yes** | a set range, so the reset moves it |
| `a8` | no | `:30`'s guard excludes GRAY8; the flag reaches nothing |
| `st16` | **yes** | through `StackConverter`, scaled by the whole stack's extremes |
| `stroi16` | no | its extremes already span the data |

The rows that agree on pixels still differ, because **the calibrated arm always installs a
calibration** — `STRAIGHT_LINE` with the fitted pair and the unit `"8-bit converted"`. A
reference carrying only `out_md5` would have scored those specimens as unaffected by a flag
that changed all of them, so `calfunc`, `calunit` and `calibrated` are columns of their own.

**And the display range comes back quantised.** `:115-116` puts the *old* range through the
*new* calibration, so it lands in calibrated units — and then the `ByteProcessor` it now sits
on stores integers. `b16r` reads `-1.9756721159060973..7.902688463624389` in the Log and
`-2..8` in the range. The `dbg` group exists to record the unrounded pair, because `:117`'s
`IJ.debugMode` line is the only place it is visible.

## 4. What is built and what is refused, by name

Read the tally off `--compare`. Built: uncalibrated **16-bit**, single image and stack,
through every command door — plus the 8-bit identity arm, which no menu row reaches and
`public static` API does.

Refused, each naming the method a ticket would build:

- **`TypeConverter.convertFloatToByte`** — 32-bit input, and calibrated 16-bit input, which
  `:32-33` turns into 32-bit input on the way past.
- **`TypeConverter.convertByteToShort` / `convertFloatToShort`** — the `"16-bit"` argument,
  reached only from `convertToGray16`, which is not built.
- **`StackStatistics` with a selection** — §2.3, and the only refusal here whose population is
  a `public static` caller rather than a menu row.

The survey **checks** a refusal rather than accepting it: the sentence must name an ij1 class
that exists in the pinned tree. A refusal naming nothing is one no ticket can pick up.

## 5. The dialog's four settings, and the two nothing reads yet

`Conversions...` is **one row** — `Executer` sends one label to one `run(arg)` — and four
writes, three of which are read outside `Edit ▸ Options`:

| checkbox | written to | read by |
| --- | --- | --- |
| Scale when converting | `prefs.DO_SCALING` | every `convertTo*` arm. **Built.** |
| Calibrate | `prefs.CALIBRATE_CONVERSIONS` | `ImageConverter.java:31`, `StackConverter.java:45`. **Built by this ticket.** |
| Weighted RGB conversions | `color_processor`'s three statics, plus the `WEIGHTED` bit that records them | `TypeConverter.convertRGBToByte` (`:103`) — where PyFiji reads a literal. Stored, unread. |
| Full range 16-bit inversions | `prefs.FULL_RANGE_16BIT_INVERSIONS` | `ShortProcessor.invert` (`:582-598`), which PyFiji has not got. Stored, unread. |

**Two of the four store a value nothing here reads**, and that is recorded rather than
avoided: writing what ij1 writes is this row's job and having a reader is the other row's.
Both are named in `options.NOT_TRANSCRIBED` under keys that are not arguments, and
`tests/test_options.py` asserts that split so a dead entry cannot accumulate.

Two smaller findings about the settings themselves:

- **`Prefs.weightedColor` is a shadow, not the value.** `Prefs.java:562-564` reads the bit and
  then *sets the factors*; `Functions.java:2961-2963` **recomputes** the bit from the live
  factors after a macro has moved them, rather than trusting it. Two independent sites treat
  the weights as authoritative, so `color_processor` is the one store and the key is
  provenance.
- **`Prefs.fullRange16bitInversions` has no bit constant, no load and no save** — six
  appearances in 1.54p, none of them persistence. That is
  `OPEN_GRAYSCALE_JPEGS_AS_RGB`'s shape and not `CALIBRATE_CONVERSIONS`'s: a commented-out
  pair is a preference somebody switched off, and no pair at all is a field that was never
  one. The first draft of the key's note asserted a load and a save at cited line numbers,
  from reading rather than grepping, and both were invented.

And the asymmetry at `:192-195`: `weighted` is the state on the way **in**, so unticking
always restores thirds while ticking writes BT.601 only when the box has just *become*
ticked. A user who set custom weights from a macro and re-accepts this dialog keeps them; one
who unticks it loses them. The natural tidy-up — write BT.601 whenever the box is ticked —
silently discards a live setting, so a test pins it.

## 6. What the review caught, which is the part worth keeping

The change was reviewed adversarially before it landed, and the findings fall into three
classes. All three are worth recording because none of them would have failed a test.

**Line citations drift when they are written rather than derived.** Roughly a dozen of this
change's `File.java:N` citations named the wrong line: method spans that overran their
closing brace, a refusal citing the `case FLOAT` arm for the byte passthrough, and a whole
block in `_convert_stack` that was uniformly one line early. One named a method,
`TypeConverter.convertShortToShort`, that **does not exist** — and another described
`Options.reset` as resetting the Blitter, the Wand and eleven statics when it is three lines
that show a modal and set a flag. `tools/line_citations.py` cannot catch any of these: it
checks citations that name a line *and a value in the same statement*, and a bare span
carries no oracle. The fix was to derive every span from the pinned tree with a brace-matcher
rather than fix them one at a time from a reviewer's reading.

**Prose counts go stale the moment a specimen is added**, and this document was the worst
offender: it claimed eight specimens, six groups and eighty-nine rows after the ticket had
added a ninth specimen, and its tally was wrong in all four numbers. Hence the note at the
top. Where a count is load-bearing it now says which command prints it.

**Two of the instruments were wrong and both failed silently**, which is the same shape
twice: *a comparison between two values that have both been through the same lossy step is
not a measurement*.

- `hex16` rendered every double as sixteen zeros — Nashorn applies ECMAScript semantics to
  `>>>`, so it converts to a 32-bit int and masks the shift count by 31. The `fit` group's
  verdict is `got === closed`, and with both sides destroyed identically every row answered
  `closed-form` while saying nothing. The `rangev` column beside it still read correctly, so
  nothing in the table looked wrong. Caught only because PyFiji's `struct.pack` disagreed —
  i.e. by a second implementation, which is the only thing that could have caught it.
- The survey drove the `dbg` group through the wrong door. The two doors disagree on three
  specimens out of ten, and `a8` — which is in the set purely as a *control*, to show the
  flag does nothing to an 8-bit image — is one of them. The control earned its place twice.

And a third, found by the review rather than by me: `in_md5` is the column the survey's own
header calls *"what says the two languages agree"*, and for two drafts **nothing compared
it**. The Python specimen recipe could have drifted from the JavaScript one and every
`agrees` row would have been PyFiji faithfully reproducing ij1 on a different specimen. It is
compared now, before the conversion runs, and it is checked separately from the output cells
because it is a property of `make_image` rather than of the method under test.
