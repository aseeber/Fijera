# `ij.plugin.filter.Transformer` — four rows of `Image ▸ Transform`, measured

[#446](https://github.com/aseeber/PyFiji/issues/446). `Flip Horizontally`, `Flip Vertically`,
`Rotate 90 Degrees Right` and `Rotate 90 Degrees Left`, all four backed by one ninety-two-line
class and all four unbuilt before this ticket.

The reference is `docs/wayfinder/transformer-reference.tsv`, built by
`tools/transformer_reference.js` under `jjs -cp ij-1.54p.jar` with **no Fiji running** and no
lock held, and diffed cell for cell by `tools/transformer_survey.py --compare`. **738 cells over
122 cases in 8 groups, 738 agreeing, 0 disagreeing, 0 recorded as RAISED** — read off the
comparison, not typed. The env table records `prefs.loaded=false` and `ij.instance=false`, which
is #89's warrant that the run measured ij1 and not this install.

## §1 The argument decides which *shape* of plugin it is, and that is the whole class

`Transformer.setup:21-24` is four lines:

    if (arg.equals("fliph") || arg.equals("flipv"))
        return IJ.setupDialog(imp, DOES_ALL+NO_UNDO);
    else
        return DOES_ALL+NO_UNDO+NO_CHANGES;

Two flag words, and everything downstream follows from which one a row gets:

| rows | flag word | `NO_CHANGES` | `run(ip)` called | what it edits |
| --- | --- | --- | --- | --- |
| `Flip Horizontally`, `Flip Vertically` | 287, or 319 on a stack | clear | **once per slice** | the processor it was handed |
| `Rotate 90 Degrees Right`/`Left` | 415 | set | **once** | the `ImagePlus`'s whole stack |

The numbers are the `setup` group's `flags` cells. 319 is 287 plus `DOES_STACKS` (32), which
only `IJ.setupDialog` can add and only on a stack — so the difference between one call and *n*
is made outside this class, by a method whose other arm is a modal dialog.

`notanarg` is in the table on purpose. `:23`'s `else` catches every argument that is not a flip,
so a fifth one takes **415** and then falls off the end of `run`, which has three `if`s and no
`else` either. An unknown argument is a silent no-op with `NO_CHANGES` set.

## §2 The origin reflection runs once per slice, so the parity of the slice count is the answer

The headline. `run:33-34` is inside the per-slice call:

    if (transformOrigin && r.x==0 && r.y==0 && r.width==ip.getWidth() && r.height==ip.getHeight())
        cal.xOrigin = imp.getWidth()-1 - cal.xOrigin;

`cal` is the image's one `Calibration`, fetched fresh at `:28` on every call, and `x -> w-1-x`
is its own inverse. The `origin` group flips a 24×18 specimen with the origin at `(5, 3)`:

| slices | calls | `fliph` → `xOrigin` | `flipv` → `yOrigin` |
| --- | --- | --- | --- |
| 1 | 1 | **18.0** | **14.0** |
| 2 | 2 | 5.0 | 3.0 |
| 3 | 3 | **18.0** | **14.0** |
| 4 | 4 | 5.0 | 3.0 |

Every slice's pixels flip in all four rows. The calibration origin ends up reflected on an odd
stack and back where it started on an even one, and nothing in the class notices — there **is** a
`firstSlice` field (`:14`) for exactly this kind of once-per-image work, and `run` does not
consult it. Reproduced rather than repaired.

The rotating arms are the control in the same group: `calls` is **1** at every slice count,
because their flag word carries no `DOES_STACKS`, and the whole stack still turns (`stackSize`
unchanged, `w`/`h` swapped to 18×24). Two rows of one submenu, one class, and they disagree about
what a stack is.

## §3 A quarter turn renames the axis it turns about

`run:70-74` swaps the units when `getXUnit()` and `getYUnit()` differ. `Calibration.setXUnit`
(`:107-110`) is `setUnit(unit)` — it writes the single `unit` field, which is both the default
and x's (`getXUnit:151-153` is `return unit`) — and `getZUnit:159-161` is
`zunit!=null?zunit:unit`. The `units` group, after `Rotate 90 Degrees Right`:

| x / y / z before | xUnit | yUnit | zUnit |
| --- | --- | --- | --- |
| `pixel` / — / — | pixel | pixel | pixel |
| `mm` / `mm` / — | mm | mm | mm |
| `mm` / `cm` / — | cm | mm | **cm**, and it was `mm` |
| `mm` / `cm` / `um` | cm | mm | µm |
| `mm` / *empty* / — | mm | mm | mm |

So an image calibrated `mm` in x, `cm` in y and nothing in z reports a **z** unit of `cm` after a
rotation about the z axis. Two lines of `Calibration` decide it and `Transformer` cannot see it
happen. The fourth row is the control: a z unit of its own is not overwritten, because the
fallback is not taken. (`µm` and not `um` — `sanitizeUnit:126-134` rewrites it on the way in.)

Beside it, `pixelWidth` and `pixelHeight` swap **unconditionally** (`:67-69`), in all five cases,
including the three where the units do not move. A reader who expected the four statements to
travel together would be wrong about three of the five.

The fifth row is the other asymmetry in `Calibration`: `setYUnit("")` stores **null** rather than
the empty string (`:114-119`), so `getYUnit()` falls back to `unit` and the two agree — no swap.

## §4 The rotations ignore a selection and the flips do not

`ImageProcessor.flipHorizontal:1659-1668` loops `x<roiWidth/2` and `flipVertical`'s four
overrides walk the ROI's rows; `rotateRight:1673-1674` and `rotateLeft:1687-1688` read `width`
and `height` and no line of either mentions the rectangle. The `roi` group sets an inner
rectangle on each specimen and reports two independent observables:

| door | output of a 24×18 | the output's own rectangle |
| --- | --- | --- |
| `rotateRight` / `rotateLeft` | **18×24** | `[x=0,y=0,width=18,height=24]` — the whole of it |
| `flipHorizontal` / `flipVertical` | 24×18 | `[x=3,y=2,width=14,height=11]` — the source's |

A rotation hands back a *fresh* processor, which never had the rectangle; a flip hands back the
one it was given, which still carries it. So `Flip Horizontally` on a selection flips the
selection and `Rotate 90 Degrees Right` on the same selection turns the whole image, and the two
rows are adjacent in the menu.

## §5 Both rotations go through `int`, and that is where a NaN dies

`getRow(int[])` is a loop of `getPixel` (`:1142-1145`) and `putColumn(int[])` a loop of
`putPixel` (`:1187-1190`), so the two rotations move every pixel through an `int`.
`FloatProcessor.getPixel:302-307` is `Float.floatToIntBits` and `putPixel:383-386` is
`Float.intBitsToFloat`, and the first collapses every NaN to the canonical `0x7fc00000`. The
`nan` group, over an f32 specimen carrying a payloaded NaN, both infinities and a negative zero:

| door | patterns out |
| --- | --- |
| `rotateRight` | `7f800000, 7fc00000, 80000000, ff800000` |
| `rotateLeft` | `7f800000, 7fc00000, 80000000, ff800000` |
| `flipHorizontal` | `7f800000, 7fc00000, 80000000, ff800000` |
| `flipVertical` | `7f800000, **7fc0dead**, 80000000, ff800000` |

`flipVertical` is the one door of the four written as four overrides on the pixel arrays
themselves, and it is the one that keeps the payload. The two infinities and the signed zero
survive all four, which is what makes this a finding about NaN and not about the detour in
general.

`flip_horizontal`'s existing docstring already had half of this (#352); what is new is that it is
**every** pixel for a rotation and only the swapped columns for a flip — an odd-width flip keeps
its middle column's NaNs and no rotation keeps anything.

## §6 `createProcessor` decides the output's range, and RGB is the type that loses it

`:1675` and `:1689` are `createProcessor(width2, height2)`, four overrides with three rules. The
`range` group drives each specimen with the source's range unset and then set to `3..7`:

| specimen | `srcMin`/`srcMax` after | output `min`/`max` |
| --- | --- | --- |
| `b8`, `inv8` | 3.0 / 7.0 | 3.0 / 7.0 |
| `s16`, `sig16` | 3.0 / 7.0 | 3.0 / 7.0 |
| `f32` | 3.0 / 7.0 | 3.0 / 7.0 |
| `rgb` | 3.0 / 7.0 | **0.0 / 255.0** |

`ColorProcessor.createProcessor:98-102` is a bare `new ColorProcessor(w,h)` — no colour model and
no `setMinAndMax` — where `ShortProcessor:185` and `FloatProcessor:238` call it unconditionally
and `ByteProcessor:139-140` under `baseCM!=null`. So RGB is the one type whose 90-degree rotation
discards the display range it had.

The `unset` half of the group is the other finding, and it is #411's from a second direction:
`FloatProcessor:238`'s `setMinAndMax(getMin(), getMax())` **scans** when the range has never been
set. The f32 specimen carries both infinities and `findMinAndMax` skips NaN and not those, so the
output's range is `-Infinity..Infinity` — and the *source's*, read back afterwards, is the same
pair, because the rotation is what materialised it. A getter that caches is a statement.

`inv8` says the other half of the rule: `isInvertedLut()` is **true** on the output of all four
doors and its LUT digest differs from `b8`'s, because three of the four constructors are handed
`getColorModel()`. RGB's is a `DirectColorModel` with no table at all, which the `lut` cell spells
`direct`.

## §7 `StackProcessor.rotate90Degrees` empties the stack it was given

`:154-176` is `resize`'s loop with a different middle, and it carries `resize`'s two
consequences. `:163` is `stack.deleteSlice(1)` inside the loop, which is ij1's own comment at
`:103-105` — *"To reduce memory requirements, the orginal stack is deleted as the new stack is
created"*. The `stack` group drives the class directly so the source's fate is a cell:
`srcSizeAfter` is **0** for all six specimens through both doors, `outSize` is 3, and `labels`
comes back `alpha,beta,gamma` — in order, precisely *because* the loop always reads slice 1.

`Transformer.run:66` does not hand over a duplicate, and does not need to: `imp.setStack(null,
s2)` replaces the whole thing two statements later.

One thing it does that `resize`, `crop` and `applyTable` do not: `:170-174` gates
`IJ.showProgress` on `!Interpreter.isBatchMode()`, while `showStatus` at `:160` is **not** gated.
Two calls, one condition between them, and ij1 put the condition on only one — so a batch macro
still writes `Rotate: 3/8` to the status line and draws no bar. It is the single method of the
five where the flag reaches the bar.

## §8 What is not here

`rotateOverlay:79-90` stops at `Overlay.rotate:355-368` (not yet transcribed in `ij1/overlay.py`;
`ij1/rotator.py:437` refuses at the same method, and these two rows plus `Rotate... ` are the
only callers in the pinned tree) rather than `Overlay.translate(double,double)` (`:196-200`,
already transcribed as `translate_double` in `ij1/overlay.py`). `transformer.rotate_overlay` is
the refusal.

**It is unreachable on any image without an overlay.** `setup:19-20` leaves the field null when
`imp.getOverlay()` is null and `:80` tests it, so the arm is simply not taken — which is a
cleaner absence than `Rotator`'s, whose own `setup:49-50` manufactures an *empty* overlay and so
had to reason about `size()>0` instead.

No cell measures it. A reference row recording what ij1 does to an overlay would be a number with
nothing on the other side of the comparison, which is `command_lister`'s rule and the honest
shape of a named absence.

The translation at `:86` is worth writing down even so, because it is what makes a square
rotation not a square rotation: turning about `(w/2, h/2)` leaves the overlay centred there while
the *rotated image*'s centre is `(h/2, w/2)`, and `translate(ycenter-xcenter, xcenter-ycenter)`
is exactly the move between them. On a square image both differences are zero. And `:81-82` is
`/2.0` where `Rotator.run:78` is `/2` on the same two numbers — two classes turning an overlay
about the centre of an image, disagreeing about where the centre of an odd-sized image is, by
half a pixel, in two files.

## §9 What the landing cost the tree

`ImageProcessor.rotateRight` and `rotateLeft` were absent, and their absence was already
**named**: `image_processor.resize:849-855` refuses `resizeLinearly` by listing
`rotateLeft, rotateRight, getRow and putRow` as *"four methods PyFiji has no spelling for"*. Two
of the four now exist. The refusal stands — `resizeLinearly` also needs the `float[]` overloads of
`getRow`/`putRow`, which are a different pair of methods (`:1148-1154`, `:1180-1183`) and go
through `getf`/`setf` rather than through the `int` detour this ticket measured.

`StackProcessor` gained `rotate90Degrees`, `rotateRight` and `rotateLeft`, taking it from six of
ij1's fourteen methods to eight.
