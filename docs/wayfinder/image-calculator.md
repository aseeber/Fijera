# Image Calculator's coercion is on the processor, not on the blitter

Findings from [Process ▸ Image Calculator..., three option strings and five call
sites](https://github.com/aseeber/PyFiji/issues/86). **The reference is built and the
transcription is not** — 910 rows in `docs/wayfinder/image-calculator-reference.tsv`,
measured from ij1 1.54p with no Fiji running, and four behaviours settled that a
transcription written from the source alone would have got wrong.

Read this before writing `ij1/image_calculator.py`. Each section below is a place where the
obvious reading of `ImageCalculator.java` is wrong or incomplete.

## The instrument, reused from #85 with no change

```bash
"$JRE/bin/jjs.exe" -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/image_calculator_reference.js
```

910 rows in 4.4 seconds, no window, no `IJ_Prefs.txt` reachable. `ImageCalculator` passes
`docs/agents/measuring.md`'s mechanical test: the static `run(img1, img2, options)`
(`:95-98`) reaches `calculate(.., apiCall=true)`, which returns before the recorder block
and never calls `show()`; `WindowManager` is touched only through `img1.getWindow()`, null
for an image that was never displayed.

14 pairs × 13 operators × 5 modifier combinations. Every row records the returned image's
digest **and `img1`'s digest afterwards**, because without `create` the result is written
into `img1` — and `calculate:157-158` then returns `img1` itself, so the return value alone
cannot tell "operated in place" from "did nothing".

## 1. The type coercion is on `<X>Processor.copyBits`, and the blitters' own type branches are dead

This is the finding that most changes the shape of the code. `ImageCalculator` ends at
`ip1.copyBits(ip2, 0, 0, mode)` (`:260`), and it is easy to read the four `Blitter`
implementations as the whole of the arithmetic. They are not: each `copyBits` **converts the
source first**, and each converts differently.

| destination | what it does to the source | citation |
| --- | --- | --- |
| `ByteProcessor` | `ip.convertToByte(true)` — **scaled** by the display range | `ByteProcessor.java:497` |
| `ShortProcessor` | `ip.convertToShort(false)` — **not** scaled | `ShortProcessor.java:458` |
| `FloatProcessor` | `ip.convertToFloat()` | `FloatProcessor.java:440` |
| `ColorProcessor` | `ip.convertToRGB()` | `ColorProcessor.java:623` |

So an 8-bit destination's result depends on the **display range of `img2`**, which is not an
argument to anything and appears nowhere in `ImageCalculator.java`. A 16-bit destination's
does not. That asymmetry is one line in each of two files and there is no comment on either.

**And it makes `ByteBlitter`'s `ColorProcessor` branch unreachable through this path.**
`ByteBlitter.java:38-47` has a whole arm for an RGB source, taking `pixels32[i] & 255` — the
**blue** byte, with an inverted-LUT variant. Measured against it:

```
ByteProcessor.copyBits(ColorProcessor, COPY)  ->  16, 49     the unweighted RGB mean
new ByteBlitter(bp).copyBits(cp, COPY)        ->   5, 15     the blue byte
```

The command takes the first. So that arm is live only for a caller who constructs a
`ByteBlitter` directly, and transcribing it as part of Image Calculator would be building a
branch this command cannot reach — with a plausible wrong answer waiting in it.
`FloatBlitter`'s `if (!(ip instanceof FloatProcessor)) ip = ip.convertToFloat()` (`:38-39`)
is dead the same way, and harmlessly so.

**This was found by disbelieving a probe.** The reference's RGB-into-8-bit row read
`1,0:16` where the source's blue byte is 5. Reasoning from `ByteBlitter` predicted 5 three
times over; measuring the two call paths side by side settled it in one run.

## 2. `MULTIPLY` and `DIVIDE` with a 32-bit source route through float, and nothing else does

Both integer processors open with the same three lines:

```java
boolean temporaryFloat = ip.getBitDepth()==32 && (mode==Blitter.MULTIPLY || mode==Blitter.DIVIDE);
if (temporaryFloat) {
    FloatProcessor ipFloat = this.convertToFloatProcessor();
    new FloatBlitter(ipFloat).copyBits(ip, xloc, yloc, mode);
    setPixels(1, ipFloat);
}
```

(`ByteProcessor.java:491-496`, `ShortProcessor.java:452-457`.) So multiplying an 8-bit image
by a 32-bit one is computed in float and converted back, while **adding** them is computed in
bytes with the source scaled to 0..255 first. Two of fifteen modes take a different route
through the whole method, on a condition about the *source's* bit depth. A transcription with
one coercion per destination type would be wrong on exactly those two modes and right on the
other thirteen.

## 3. `ShortBlitter`'s MULTIPLY overflows int32, so two bright images go black

`(srcPixels[i]&0xffff) * (pixels[j]&0xffff)` is an **int** multiply, and 65535² is
4,294,836,225 — which does not fit. It wraps negative, and the guard immediately after is
`if (dst<0) dst = 0`, so the clamp that looks like it protects the bottom of the range is what
turns saturation into **zero**:

```
a16 * b16, both 65535 at (6,0)   ->  0        (Add at the same pixel -> 65535)
a16 * b16, 300 * 2               ->  600
32767 * 65535 = 2,147,418,113    ->  65535    just under 2^31, so it clamps normally
```

Measured, and it is in the reference's `probes` column at `6,0` for every 16-bit row so it
cannot be lost. `ByteBlitter`'s MULTIPLY cannot overflow (255² = 65025), so the two integer
blitters are **not** one implementation with a width substituted.

## 4. Three things decide the output type, and the option string is only one

`calculate:146-149`:

```java
if (img1.getCalibration().isSigned16Bit() || img2.getCalibration().isSigned16Bit())
    floatResult = true;
if (floatResult && !(img1.getBitDepth()==32 && img2.getBitDepth()==32))
    createWindow = true;
```

Measured consequences, all in the reference:

- **`32-bit` without `create` still returns a new image.** `returned=new`, `bits=32`. The
  second clause promotes it, because the inputs are not both already 32-bit. So the four
  modifier combinations are really three behaviours, and "in place" is available only when
  `32-bit` is absent.
- **A signed 16-bit calibration forces 32-bit for every option string**, the bare one
  included — `bits=32` on all five. So a transcription that read the type off the options
  would be wrong on any image `Image ▸ Properties` has marked signed.
- **`stack` on single-plane images is inert**, and stays in place: `processStack &&
  (size1>1||size2>1)` (`:153`) is false, so it falls through to `doOperation`.

Of 910 rows, **351 return `img1` itself and 559 return a new image** — so the in-place path is
38% of the surface, not an edge case.

## 5. A preference reaches the pixels, and PyFiji's registry has no entry for it

`FloatBlitter.divideByZeroValue` is `(float)Prefs.getDouble(Prefs.DIV_BY_ZERO_VALUE,
Float.POSITIVE_INFINITY)` (`FloatBlitter.java:15`), settable from
`Edit ▸ Options ▸ Misc...`, and `DIVIDE` branches on it:

```java
boolean useDBZValue = !Float.isInfinite(divideByZeroValue);
...
if (useDBZValue && src==0.0) pixels[dstIndex] = divideByZeroValue;
else                         pixels[dstIndex] = pixels[dstIndex]/src;
```

There is a second line worth transcribing beside it: `if (divideByZeroValue==Float.MAX_VALUE)
divideByZeroValue = Float.POSITIVE_INFINITY` (`:16-17`), which quietly rewrites one specific
stored value into the sentinel that disables the whole branch.

[ADR 0011](../adr/0011-preferences.md) requires a new command to add its key to `prefs.py`'s
registry with the ij1 site that reads it, or to record why the key is inert. **This one is
live and PyFiji has no entry for it.** The team's own file has `div-by-zero=Infinity` — ij1's
default — so at their setting the branch is off and float division runs IEEE-style, giving
`-Infinity`, `Infinity` and `NaN` (measured, at `0,0`, `6,0` and `3,0` of the `a32/b32`
rows). The reference records the value in a `dbz` column, so that claim is checkable rather
than asserted, and the *other* arm is unmeasured — a specimen gap for whoever builds this.

Integer `DIVIDE` has no such preference and no such arm: `src==0` gives **255** on 8-bit and
**65535** on 16-bit, unconditionally.

## What a transcription owes, in the order the evidence suggests

1. **The four blitters**, 15 modes each, as functions over planes — PyFiji has no
   `ImageProcessor` ([#96](https://github.com/aseeber/PyFiji/issues/96)), so `copyBits` has
   no natural home and one module standing in for the interface plus its four
   implementations is the shape `image_plus.py` already set a precedent for. Skip the two
   dead type branches and say why.
2. **The coercion layer**, which is the real finding above: per-destination conversion plus
   the `temporaryFloat` special case. PyFiji has `convert_short_to_byte` and
   `convert_rgb_to_byte` in `type_converter.py`; `convertToShort(false)`, `convertToFloat`
   and `convertToRGB` are absent.
3. **`ImageCalculator` itself** — `getOperator`'s substring scan with its `xor`-first special
   case (`:131-132`, there because "XOR" contains "or"), the three flags, `doOperation`,
   `createNewImage`'s `min(w) × min(h)` (`:279-280`, measured 5×4 from an 8×6 and a 5×4 in
   **both** orders), `doStackOperation`, and the `isSigned16Bit` promotion.
4. **The `div-by-zero` preference key**, per ADR 0011.
5. **The row's dialog.** Unlike
   [Find Maxima](https://github.com/aseeber/PyFiji/issues/85) this is a `PlugIn` with
   `run(String arg)`, so ADR 0008's command protocol fits and **no `PlugInFilterRunner` is
   needed** — it needs `WindowManager.getIDList`, two image `Choice`s and two `Checkbox`es,
   all of which exist. This would be the first row that computes new pixels from two images.

## What this does not say

The reference sweeps `a8`/`b8`-style pairs at their **opened** display ranges. Since an 8-bit
destination coerces its source with `convertToByte(true)`, the display range is an input to
those rows and it is not swept — one range per specimen, whatever `Opener` left. That is the
largest known gap in the evidence, and it is the same shape as #85's unclosed specimen gaps:
named here rather than discovered later.
