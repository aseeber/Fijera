# `ij.plugin.filter.Convolver`, the one row, in Process ▸ Filters

[#413](https://github.com/aseeber/PyFiji/issues/413) — four hundred and sixty-one lines of ij1
behind a single menu label, and **the kernel ImageJ ships in the dialog sums to zero, so the
`Normalize Kernel` box it ships ticked cannot change a pixel of it.**

| row | tier | arg | measured arm | answer |
| --- | --- | --- | --- | --- |
| `Process ▸ Filters ▸ Convolve...` | specimen-dependent | `(none)` | the whole of `showDialog:70-96` | **runs**, both cells of `command-effects.tsv:325` reproduced |

> **The row runs as of [#562](https://github.com/aseeber/PyFiji/issues/562)**, which built
> `GenericDialog.addTextAreas` and the two buttons beside it. Everything below this line was
> written while it refused, and the readings are unchanged — what moved is the verdict in the
> table above and the four refusing methods in §5. `text-area-rows.md` is that landing's
> account, and §2 there is why the row runs while its *picture* reaches `arrange_grid`'s
> column-growth raise.

The module is [`src/pyfiji/ij1/convolver.py`](../../src/pyfiji/ij1/convolver.py) and the tests
are [`tests/test_convolver.py`](../../tests/test_convolver.py). The reference is
`convolver-reference.tsv` — **235 rows** measured under `jjs` with no Fiji running, by
`tools/convolver_reference.js`, and diffed by `tools/convolver_survey.py --compare`: 1,410
cells, all agreeing, none refused.

**No Fiji was launched and no lock taken.** `tools/fiji_locks.py --census` puts the oracle in
the *neither* bucket, which is where `docs/agents/measuring.md` §3 says a question about
`ij/process` and `ij/plugin/filter` belongs. `docs/wayfinder/fiji-locks.md` §3 records what
that classification cost here, which is the first instrument in that bucket to build a real
`java.awt.Dialog` — twelve of them, none ever shown.

## 1. The row is one row and the class is eight methods of arithmetic, so most of this table is not the row

`Convolve...` stops in PyFiji at `Convolver.java:81`, the eighth statement of `showDialog`.
That makes it a `NeedsMechanism` row: `destination_check.py` counts it discharged in place,
`command_survey --pane backlog` keeps it, and it turns green the day
`GenericDialog.addTextAreas` lands.

That could have been the whole ticket and it is not, because the class underneath the dialog
is ij1's **general** convolver and eleven other ij1 classes call its public
`convolve(ip, kernel, kw, kh)` without going near a menu. So the reference drives the doors
rather than the click: 223 of its 235 rows are `convolve`, `convolveFloat1D`, `getScale` and
the two kernel decoders, and 12 are the click. `tests/test_convolver.py`'s
`test_the_arithmetic_under_the_dialog_is_built_even_though_the_click_is_not` is that split as
an assertion, and it exists because a `NeedsMechanism` row is *allowed* to be a stub and this
one must not be.

**Three calls in `showDialog` could have been the refusal and are not**, which is why the
mechanism was named by driving rather than by reading the source:

* `:76` `GUI.newNonBlockingDialog(title, imp)` — `Prefs.nonBlockingFilterDialogs` is clear on
  this desktop *and* the specimen has no window, so ij1 takes the `else` arm and hands back a
  plain `GenericDialog`. `gui.new_non_blocking_dialog` has that arm.
* `:77`, `:80` `setInsets` and `:78` `addMessage` — built.
* `:83` `makeButtonPanel` — behind `!GraphicsEnvironment.isHeadless()`, and a named absence
  besides.

`Convolve...` is the **second** label on `GenericDialog.addTextAreas`. `Analyze ▸ Calibrate...`
was the only one until this ticket, which made that mechanism the cheapest in the queue to
mistake for an incident; the count is `command_survey --pane mechanism`'s and not this
sentence's — **and it was four by the time the name was paid**, which is the sentence's own
caution arriving. #561 re-filed `Process ▸ Batch`'s two onto it eight tickets later.

## 2. The default kernel sums to zero, and that is the third answer this port has measured to the same question

`defaultKernelText` at `Convolver.java:33` is a 5×5 of twenty-four `-1`s around a `24`.
`getScale` (`:355-363`) is a sum and a guard:

    if (sum!=0.0) scale = 1.0/sum;

so the scale is **1.0**, `normalize` defaults to true (`:25`), the checkbox is drawn ticked
(`:34`, `:84`), and none of it changes an answer. The `scale` group of the reference is one
row per kernel with the scale as an IEEE bit pattern and the sum beside it;
`default5`'s value is `3ff0000000000000` and its note is `sum=0000000000000000`.

Three tickets have now measured a kernel's sum deciding which arm of a convolver is live, and
each got a different answer:

| ticket | kernels | sum | what it reached |
| --- | --- | --- | --- |
| [#433](https://github.com/aseeber/PyFiji/issues/433) | `Process ▸ Shadows`, all nine | 1 | nothing — three of `convolve3x3`'s four decisions stayed unreachable |
| [#427](https://github.com/aseeber/PyFiji/issues/427) | `ImageProcessor.sharpen` | 4 | `convolve3x3`'s `(sum + scale/2)/scale` rounding term, for the first time |
| #413 | `Convolver`'s shipped default | **0** | `getScale`'s `sum!=0.0` guard, which neither other class has |

`sobel3` is in the table for one reason: it also sums to zero and it is not the default, so
`default5`'s zero is a property of the class rather than of a table built to find one.

## 3. The kernel is decoded by a window-closing method

`showDialog`'s macro arm is `gd.showDialog()`, and `GenericDialog.showDialog:1508-1511` under
macro options is `dispose()` and nothing else. `dispose` (`:1939-1950`) calls
`finalizeRecording` (`:1573-1589`), which calls **the first** dialog listener once —
Convolver's only listener is itself. So:

    showDialog → gd.showDialog() → dispose() → finalizeRecording() → dialogItemChanged()
                                                                   → decodeKernel()

and nothing else on that path ever calls it. If `dispose` did not, `kernel` would still be
`null` when `run:67` reached `convolve`, and `:196` would return false having touched nothing
— a macro `Convolve...` that runs, reports success and leaves the plane byte for byte.

The `decode` group drove the real chain twelve times rather than reading it, which is what
puts `convolver_reference.js` in the *neither* bucket despite constructing a dialog per row.

`dialogItemChangedCalled` (`:39`, assigned at `:103`) is **read nowhere in ij1**. That is a
claim no measurement can make, so `test_the_field_ij1_writes_and_never_reads_is_dead_in_the_pinned_tree`
counts the mentions in the pinned tree instead: two, a declaration and an assignment.

## 4. The two decoders disagree about which kernels are legal and what a bad token is worth

`decodeKernel:112` forks on whether the kernel text contains a newline:

|  | newline, `:114-142` | no newline, `:152-178` |
| --- | --- | --- |
| shape | `kh` = rows, `kw` = first row's tokens | `kw = kh = (int)sqrt(n)` |
| non-square | allowed | inexpressible |
| 1×N and N×1 | allowed, if odd | refused — `kw>=3` at `:161` |
| surplus tokens | a row-length error | **silently dropped** by `n = kw*kh` |
| an unparsable token | `parseDouble(s, 0.0)` → `0.0` | `parseDouble(s)` → **NaN** |

Both halves of the last two rows are cells of the reference, over the same tokens in the same
positions:

* `nonewline_10` and `nonewline_9` have **identical** `probe` cells and both report
  `3x3/ok/norm` with an empty note. The tenth token is never read and never mentioned, so a
  macro carrying a malformed kernel convolves with a *different* one rather than failing.
* `newline_garbage` holds `1=00000000` where `nonewline_garbage` holds `1=7fc00000`. Every
  other coefficient agrees, so the divergence is the token and not the decoder's idea of the
  shape.

`newline_ragged` is the one whose array is worth reading: `err` is assigned at `:126` and the
loop **does not stop**, so the skipped short row leaves `i` where it was and the third row's
coefficients land in the second row's slots with the tail left at zero. It returns false, so
nothing uses it — recorded because a transcription that returned early would build a
different array for a case nobody looks at, and there would be no way afterwards to tell
which was ij1's.

**`ij.gui.GenericDialog` knows this one command by name.** `getNextText:1494-1498` carries a
literal `cmd.equals("Convolve...")` whose entire effect is to append a newline to a recorded
kernel that lacks one. Three lines of a general-purpose dialog class exist to keep one menu
row on the decoder it was recorded from; without them a recorded kernel would replay through
the table above's right-hand column. `test_generic_dialog_hard_codes_this_one_command_name`
counts the occurrence in the pinned tree and asserts it is inside `getNextText`.

## 5. The menu never reaches `convolve`'s type handling, and `setup` is why

`convolve:195-219` opens with twelve lines of type work. None of it runs on a click.
`setup:27` declares `CONVERT_TO_FLOAT`, and `PlugInFilterRunner.java:241-254` answers that by
converting the image itself, one channel at a time, and calling `run(fp)` with a
`FloatProcessor`. So `notFloat` at `:200` is false for every pixel type the menu offers, and
five things are dead from the row:

* `:203-204`'s `throw new IllegalArgumentException("RGB images not supported")` — an RGB image
  reaches `run` as three float planes and convolves without complaint;
* `:205`'s `convertToFloat()`;
* `:211-216`'s `convertToByte(false)` / `convertToShort(false)` / `setPixels(Object)`.

Fourteen rows of the reference are that throw, `outcome=RAISED`, because the public method is
ij1's own API. `test_the_rgb_refusal_cannot_be_reached_from_the_row` drives both ends: the
throw from the API, and the same pixels converted to float and convolved.

**The write-back differs between the two paths and only in the display range.** `:216` is
`ip.setPixels(ip2.getPixels())` — the raw array, so the converted processor is discarded and
the original keeps the window it had. The runner's `:260` is `ip.setPixels(i, fp)`, the
*channel* overload, whose last statement is `setMinAndMax(fp.getMin(), fp.getMax())`. The
pixels are the same — both round with `value+0.5f` and clamp, `ByteProcessor.java:1268-1279`
being where `TypeConverter.java:82-88` lands too — and the windows are not. In the reference,
`impulse16` convolved by `default5` comes back holding 24000 and displaying through `0/1000`.

That is also the one place this survey's specimen builder differs from `filters_survey`'s:
`convolver_survey._plane` pins the range its ij1 constructor would have cached, because
PyFiji spells "unset" as `dmin=None` and rescans lazily where a `FloatProcessor` scans once
and remembers.

## 6. `sum` is a `double` and the tap is a `float`, which is where the transcription was wrong

`convolveFloat:286` and `:288` are

    sum += pixels2[offset+u]*kernel[i++];

with `sum` declared `double` at `:252` and **both operands `float`**. Java's binary numeric
promotion makes the *product* a `float` — rounded to 24 bits — and widens that to double for
the addition. Widening the operands first is the reading a Python transcription reaches for,
and it is right up to the last bit of the answer.

This was not read, it was caught. `frac3` — nine coefficients none of which is exactly
representable — is the only kernel in the reference that can see the difference, and it
disagreed on **7 of its 9 rows**, always by one ulp: `row32` at `3,0` wants `426bbbbb` and a
widen-first transcription gives `426bbbbc`. The two rows that do not move are the impulses,
where eight of the nine taps multiply a zero.
`test_the_kernel_tap_is_a_float_product_and_only_the_accumulator_is_double` runs it as the
substitution rather than asserting the rule.

The same distinction bit the oracle's own `scale` group before it was a cell: the note there
sums the `float[]` it handed `getScale`, not the decimals the recipe spells. `frac3`'s
decimals sum to exactly 1.5 and its float32s to `3ff8000008000000`, and only the second is
what the scale beside it is the reciprocal of.

## 7. A convolution inside a selection reads pixels outside it

`convolveFloat` takes `x1,y1,x2,y2` from `ip.getRoi()` at `:237-241` and loops over them, but
`edgePixel` at `:279` is computed from the **image's** bounds:

    edgePixel = y<vc || y>=yedge || x<uc || x>=xedge;

So for a rectangle that touches no image edge, every source read is an ordinary
`pixels2[offset+u]` into the snapshot — no clamp, no mask, and neighbours from outside the
selection. The `roi` group's `inner` rectangle is that case, and
`test_a_convolution_inside_a_selection_reads_pixels_outside_it` drives it by moving a pixel
one row above the selection and watching a pixel inside it change while the moved pixel stays
where it was put.

The `edgePixel` test itself is an **optimisation and not a behaviour**: for an interior pixel
the clamp at `:365-371` is the identity, so the two reads are the same number by construction
and PyFiji takes the clamped gather for every pixel.
`test_the_edge_test_is_an_optimisation_and_not_a_behaviour` writes ij1's loop out longhand,
edge test included, and checks the digests match.

## 8. Two adjacent guards, two refusal shapes, and only one of them throws

`convolve`'s first four lines refuse twice and differently:

* `:196-197` returns **false** when the kernel is null or `kw*kh != kernel.length` — quietly,
  having touched nothing. The `mismatch3` rows of the `guard` group are the ones whose
  `out_md5` equals their `in_md5`.
* `:198-199` **throws** when either dimension is even.

The quiet one is the hazard: a caller that ignored the boolean would see a successful no-op.
`run:66-67` is such a caller — it discards the return value — so a `Convolve...` whose kernel
never decoded runs, reports success and leaves the plane exactly as it was.

## 9. `FINAL_PROCESSING` resets the display range, and only when there is no selection

`setup` is called twice per click: once with `""` and once with `"final"`, the second by
`PlugInFilterRunner` after the last slice. The `final` call's body is `:46-50`:

    if (arg.equals("final") && imp.getRoi()==null) {
        imp.getProcessor().resetMinAndMax();
        imp.updateAndDraw();
        return DONE;
    }

Both conjuncts. So convolving a whole image rescales what is shown and convolving inside a
rectangle does not, and that is a difference between two clicks that no pixel cell can carry.
The `setup` group's `out_md5` is the window after the call, measured from an image given
`100..400` first so the reset is a change rather than a number that happened to be right.

With a roi the `final` call falls through to `:51-60` and returns the flags again, re-`|=`-ing
a bit already set and taking a second timestamp. The reference cannot show that — its
specimens carry no selection — so the test drives it against PyFiji alone and says so.

## What is not done

* **The cancelled dialog.** `showDialog:88-89`'s `return DONE` needs `gd.wasCanceled()`, which
  is written only by the Cancel button's action listener, so no macro-driven run can reach it.
  Transcribed from source, measured nowhere — `tools/filters_reference.js`'s finding one class
  over, and `docs/wayfinder/fiji-locks.md` §3 is where the shape is recorded.
* **`save`, `open`, `makeButtonPanel` and `actionPerformed`.** Four methods behind a pointer on
  a `java.awt.Button`, refusing by one mechanism name between them —
  `convolver.BUTTONS_ABSENT`. One name and not two because `open()` also wants
  `ij.plugin.TextReader`, and
  `test_the_patterns_are_disjoint_over_every_live_refusal` allows a refusal exactly one.
* **`decodeSquareKernel`'s text-area rewrite.** `:171-172` normalises a macro's spelling into
  the newline decoder's and writes it back into the widget. `kernel_text` is updated here;
  `gd.getTextArea1().setText(...)` is on the widget the row waits for.
* **The Escape key and the progress fraction.** `:262-273` samples `IJ.escapePressed()` every
  100 ms and resets the processor on a press. `pass` is incremented and `show_progress` called;
  the escape arm is a key that was not pressed rather than a gap.
* **The one row itself.** It runs the day `GenericDialog.addTextAreas` lands, and nothing in
  this ticket brings that closer except the second row now waiting on it. Read the count off

      .venv/Scripts/python.exe tools/command_survey.py --pane mechanism

  rather than off this file.
