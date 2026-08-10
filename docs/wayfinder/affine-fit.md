# TurboReg's warp is reproduced exactly and its fit is not worth reproducing exactly

Findings for [The affine transform TurboReg supplies, and what computes it in
Python](https://github.com/aseeber/PyFiji/issues/84), on
[map #77](https://github.com/aseeber/PyFiji/issues/77). The ticket is blocked on
[#79](https://github.com/aseeber/PyFiji/issues/79) because the validation had to be against
measured output, and it is: everything numeric below comes from
[`turboreg-probe.tsv`](turboreg-probe.tsv) (ij1 and TurboReg, driven directly) and
[`affine-fit-python.tsv`](affine-fit-python.tsv) (the Python candidates, on the same planes).

**Nothing here was learned from TurboReg's source.** Two routes were used and they are the two
[ADR 0019](../adr/0019-port-provenance.md) §1 leaves open: the project's own published
description, and measured output. §5 records that the licence which closed the third route has
since changed, and why the route stays closed anyway.

## The four answers, up front

| # | The ticket's question | The answer |
| --- | --- | --- |
| 1 | What is TurboReg's affine landmark fit? | An **intensity** registration — mean square, cubic-spline, coarse-to-fine, Marquardt-Levenberg — whose *parameters* are three landmark pairs. §1 |
| 2 | What in Python computes the same thing? | The **warp**: `scipy.ndimage.map_coordinates(order=3, mode="reflect")`, exactly. The **fit**: not `skimage.transform` — an intensity registration, and `cv2.findTransformECC` is the recommendation on the ticket's own ordering. §2, §3 |
| 3 | How is the substitution validated? | The warp, **bit-identically** on 131072 pixels. The fit, by how far the reference's own 199 spots move — **≤ 0.079 px**, on a criterion measurably flat at that scale. §3, §4. *The px half was restated in a unit that moves a byte at [#120](https://github.com/aseeber/PyFiji/issues/120) — see §4's correction.* |
| 4 | The three ij1 details that are not TurboReg's | All three already transcribed, and the plugin's own comment about two of them is **misattributed**. §6 |

And one that was not asked: **`createOverlapMask` runs end to end in PyFiji and numpy with
TurboReg removed, and its output is byte-identical to ij1's on both bit depths** (§6).

## 1. What TurboReg computes, from its own published description

`bigwww.epfl.ch/thevenaz/turboreg/` is EPFL's own page for the plugin, and it is a
specification rather than a summary. Read 2026-08-08. Its General Description:

> automatically refined to minimize the mean-square difference

— the source landmarks, against the target. Its Related Work names the algorithm: Thévenaz,
Ruttimann & Unser, *A Pyramid Approach to Subpixel Registration Based on Intensity*, IEEE
Transactions on Image Processing 7(1):27-41, January 1998 — whose abstract supplies the rest:
spline processing, a coarse-to-fine pyramid, and, in its words, *"a new variation of the
iterative Marquardt-Levenberg algorithm"* for non-linear least squares.

**So the landmarks are the parameterisation, not the data.** Three pairs are six numbers and an
affine has six degrees of freedom; §III of the page says so directly, calling what an affine
needs *"a simplex—three landmarks—in each image"*. What the plugin hands `-align` is three
pairs that are **equal**, which is the identity written in landmark coordinates, and what
comes back is where the optimiser moved the source triangle. There is no correspondence
problem anywhere in this, and §2 is about the consequence.

Four further facts the page gives that no reading of the plugin would, each of which decides
something:

- **`-align` and `-transform` are always 'Accurate'.** §V.2 and §V.3: *"The quality is always
  set to 'Accurate'"*. §III says that means cubic-spline interpolation rather than
  nearest-neighbour, so the quality dial the interactive dialog exposes is not reachable from
  a macro and a port has exactly one interpolation to reproduce.
- **The output is a two-slice stack, and the plugin reads one slice.** §III describes the
  return as a stack whose first slice is the warped source and whose second is the warped
  source mask, the mask by *"nearest-neighbor interpolation"*, at *"float 32-bit"*.
  Measured: `returned_stack_size 2`, `returned_bit_depth 32`, slice 2 two-valued
  at 0 and 1. `smFRETChannelMapper:183` is `transformedImage.getProcessor()`, which is slice 1,
  so **the mask slice is discarded unread** — and `smFRETSpotFinder.createOverlapMask` then
  builds an overlap region by hand out of a second pair of TurboReg calls. The information it
  wants was already in the return value it threw away.
- **The mask convention is the page's, not an inference.** §III: data outside the initial
  image frames is *"considered as irrelevant"* and every pixel inside them relevant — which
  is what makes the mean square well-posed and what §3's reproduction of the mask is checked
  against.
- **`-hideOutput` is documented as plugin-to-plugin only.** §2.6.1 says nothing can be
  retrieved from inside a macro under it — neither the image nor the refined landmarks — and
  that it is *"useful only in the plugin-to-plugin case"*. The plugin uses `-hideOutput`
  **and** reflection, which is §VI's own recipe verbatim, so its call is the documented one
  and not a trick.

### The fit is small, and that is a measurement about this specimen

TurboReg moves the three source landmarks by **3.807, 2.806 and 3.215 px**, essentially all of
it in x. The two channels of this camera are a ~3.3 px shift plus about a part in 300 of
scale and shear:

```
M = [ 0.996799338614   0.00310996978815  -3.7951196771  ]     target -> source
    [-0.000462518634513 0.999858777002    0.182486536025]
```

It is one specimen and the map is a property of the microscope, so this is not a constant to
build anything on. It is worth recording for one reason: a port that got the *direction*
backwards would be wrong by 7.6 px and would still produce a plausible-looking QC image.

## 2. The ticket's own candidate is right for one half and wrong for the other

#84 names `skimage.transform.AffineTransform.estimate` + `warp` as the obvious candidate.
Measured, `estimate` is the wrong tool and `warp` is the wrong spelling — and the two are wrong
for unrelated reasons, which is why both rows exist.

### `estimate` fits an affine to correspondences, and there are none

`AffineTransform.estimate(src, dst)` solves for the affine through given point pairs. The
plugin's pairs going *in* are equal, so it returns the identity; TurboReg's pairs coming *out*
determine an affine exactly, so it returns TurboReg's answer to 3.4e-13. Both measured:

| `estimate` on | result | landmark error |
| --- | --- | --- |
| the plugin's input (three coincident pairs) | the identity | **3.807 px** |
| TurboReg's output | TurboReg's matrix, to `3.4e-13` | 0 |

So it never reads a pixel — `read_pixels no` is a column of the survey — and it cannot be the
substitution for a fit. What it *is* the substitution for is `loadMappingJSON`: three pairs
in, one matrix out, which at exactly three pairs is a 3x3 linear solve with no residual and
no least squares. `tools/affine_fit_survey.py`'s `matrix_through` is those four lines, and the
`estimate` row is there to check them.

### `skimage.transform.warp` does not interpolate the way `-transform` does

An affine takes `warp`'s fast path, which interpolates by cubic **convolution**, where
TurboReg (and `scipy.ndimage`) use an interpolating cubic **B-spline** — different kernels,
same name in prose. Its `mode` argument barely moves the result, which is the tell:

| recipe | max abs diff in mask | pixels differing after `convertToShort(false)` |
| --- | --- | --- |
| `map_coordinates(order=3, mode="reflect")` | **3.9e-06** | **0** of 131072 |
| `map_coordinates(order=3, mode="mirror")` | 1.62 | 127 |
| `map_coordinates(order=3, mode="constant")` | 21.13 | 584 |
| `map_coordinates(order=3, prefilter=False)` | 5.33 | 37 550 |
| `map_coordinates(order=1)` | 2.78 | 12 378 |
| `skimage.transform.warp(order=3, mode="symmetric")` | 1.08 | 4 713 |
| `skimage.transform.warp(order=3, mode="constant")` | 9.57 | 5 587 |

**The boundary condition of the prefilter is what separates the top three rows, and it is
invisible until it is swept.** Nothing in this warp samples near an edge — the shift is 3.8 px
on a 256-wide plane — but a cubic B-spline prefilter is a whole-image recursive filter, so
what is assumed at the border propagates into the middle. `"reflect"` (scipy's whole-sample
symmetric) is the convention Unser's spline work uses and the one TurboReg's output agrees
with; `"mirror"`, one letter away in the docs and the other half-sample convention, is 127
pixels out.

## 3. The warp is reproduced exactly, and the recipe is four lines

`tools/affine_fit_survey.py`'s `turboreg_warp`:

```python
sx, sy = M @ (x, y, 1)                                        # target -> source
warped = ndimage.map_coordinates(source, [sy, sx], order=3, mode="reflect")
mask   = (rint(sx) in [0, w-1]) & (rint(sy) in [0, h-1])      # TurboReg's slice 2
return where(mask, warped, 0.0)
```

Against TurboReg's own output on the reference specimen:

| | |
| --- | --- |
| mask disagreeing pixels | **0** of 131072 |
| float32 max absolute difference | **3.9e-06** counts |
| pixels differing after `convertToShort(false)` | **0** |
| ...against ij1's own 16-bit plane rather than our rounding of TurboReg's float32 | **0** |

**The mask's rule was measured, not assumed**, and the three plausible readings of
*"nearest-neighbor interpolation"* are far apart: rounding the coordinate disagrees on 0
pixels, taking the containing pixel on 254, and testing the exact coordinate against the frame
on 490. The tie case is unmeasured here — no coordinate on this specimen lands on exactly .5 —
so a port on other data should pin it rather than inherit `np.rint`'s banker's rounding by
accident.

**The zeroing is load-bearing.** `mode="reflect"` extrapolates outside the frame and TurboReg
writes 0 there, so without the mask the plane disagrees by up to 29 counts in the corner the
mask excludes. That is the only place the two conventions differ at all.

### The QC image is the ticket's second check, and it passes as a digest rather than by eye

#84 offers it as *"a second, weaker check: a two-colour merge whose alignment is visible by
eye"*. By eye is not a column, but the merge's channels are: red is
`convertToGray8(averageImageTarget)` and blue is `convertToGray8(transformedSource)`
(`smFRETChannelMapper:325-334`), so the blue channel *is* the warp, one 8-bit conversion later.
PyFiji reproduces it **byte-for-byte** — `6d3e1df8…`, ij1's own digest, 0 disagreeing pixels.

Weaker in the ticket's sense, because a conversion stands between the warp and the file.
*Which* is not what it sounds like — see #125's addendum below, where the conversion turns out
to be a gain rather than a discard. Stronger in one the ticket did not claim: it is the only
row here that exercises the **display range**
`convertToGray8` scales by, which nothing in the plugin sets and `findMinAndMax` therefore
decides — so a port that carried the warp's pixels correctly and its range wrongly would pass
§3 and fail this. Red is a control and reproduces trivially: `convertToGray8` on an image that
is already 8-bit returns it unchanged, digest for digest.

> **Settled at [#131](https://github.com/aseeber/PyFiji/issues/131), and the display range was
> the bigger half of that paragraph than it looked.** The port writes the whole merged file
> and reproduces the reference's own 264 116 bytes exactly when handed TurboReg's affine. Under
> its own `cv2` fit it does not, and the reason is entirely the range: the warped plane's
> maximum is 52 counts under TurboReg's map and 51 under `cv2`'s, so the scale factor changes
> and **98.8%** of the 8-bit channel moves where 6% of the 16-bit plane did. The 8-bit cast
> amplifies *this* re-fit rather than quantising it away, which is the opposite of what
> [#125](https://github.com/aseeber/PyFiji/issues/125) asked. `the-bar.md` §5 carries it, and
> the addendum below says how much of that sentence is about the cast and how much about `cv2`.
>
> The "returns it unchanged" half also turned out to have a cause worth naming. It is not that
> the arithmetic is the identity — it is that ij1's `isPseudoColorLut` statistic calls a grey
> ramp **pseudo-colour** (stdDev 0.062 against a rule of 20), so `convertToGray8` takes the arm
> that swaps the palette and reads no pixel at all. On the other reading of that method name
> the arm that runs rebuilds the pixels from the rendered screen, and it is still refused by
> name in `ij1/image_converter.py`.

### The cast is a gain, and the re-fit's damage is one integer wide

[#125](https://github.com/aseeber/PyFiji/issues/125) asked whether `convertToGray8` quantises
a re-fit's difference away, on the reading that an 8-bit cast *"throws away most of the 16-bit
range"*. Run per candidate — the `qc` group of `affine-fit-python.tsv`, one row set per fit,
each one warped through its own affine — the premise is wrong twice over, and the two reasons
are independent of each other.

**The range it throws away is empty.** The warped source occupies 0 to 52 counts of a 16-bit
plane, nothing in the plugin sets a display range, and `findMinAndMax` therefore hands the
cast `256/(52-0+1)` — a scale of **4.83**. Read the reference's own two planes against each
other and consecutive 16-bit values sit four or five bytes apart, never zero: the map is
strictly increasing across the whole occupied range, so two pixels differing by one count
cannot land on the same byte. **This conversion is a gain rather than a compression**, which
is why the 8-bit count below can equal the 16-bit one and can never come in under it.

**What does move the file is one integer.** The scale is `256/(hi-lo+1)`, so a fit that shifts
the plane's own extreme changes the divisor and every pixel with it. Of 131 072 pixels:

| candidate | `display_max` | 16-bit plane | 8-bit channel | mean, 8-bit |
| --- | --- | --- | --- | --- |
| TurboReg — the reference | 52 | — | — | — |
| `SimpleITK.MeanSquares+affine` | **52** | 4 661 | **4 661** | 0.18 |
| `cv2.findTransformECC(AFFINE)` | 51 | 7 967 | 129 529 | 2.15 |
| `scipy.least_squares(lm)+pyramid` | 51 | 22 552 | 129 538 | 2.46 |

`SimpleITK` lands on the reference's own maximum and its 8-bit channel then differs on
**exactly** the pixels its 16-bit plane does — not one difference added by the cast and not
one lost to it, which is the gain above showing up as an equality. The other two miss by one
count and saturate.

**So the count is the wrong unit for a bar, and the table is what says so.** Those two
saturated candidates have 16-bit planes differing by a factor of nearly three, and their
8-bit counts come out nine pixels apart. Above the rescale threshold `disagreeing_px` reports
*rescaled* and carries no information about the warp underneath it — the same objection
[`the-bar.md`](the-bar.md) §2 made to pricing the fit in pixels of displacement, arriving at
a third rule. §5 of that document is where the bar itself is written down.

One consequence is not about measurement at all: **the candidate the port did not take is the
only one whose QC image is not saturated.** That is a fact about the reference's own extreme
pixel and not about anybody's registration — `SimpleITK` is no more correct here than `cv2`,
it is luckier — but it is the kind of fact that should be visible when the port's fit is next
weighed against an alternative, which is why `tests/test_affine_fit.py` asserts it rather than
leaving it in this paragraph.

## 4. The fit is validated in the units the port is judged in, because the criterion is flat

Three candidates that read pixels, each returning a target-to-source matrix, scored three ways.
`spot displacement` is how far the **199 spots of the committed reference** move when the
candidate's map is used instead of TurboReg's — a map is not an output, it is stage 2's input,
so this is the only column in the units anything downstream cares about.

| candidate | landmark error | mean square | spot displacement (max / median) |
| --- | --- | --- | --- |
| TurboReg (the reference) | — | 8.148075 | — |
| `SimpleITK` `MeanSquares` + `AffineTransform` | 0.0551 px | 8.154676 | 0.0786 / 0.0366 px |
| `cv2.findTransformECC(MOTION_AFFINE)` | 0.0699 px | 8.151893 | 0.1307 / 0.0610 px |
| `scipy.least_squares(lm)` + pyramid, hand-rolled | 0.2695 px | **8.109408** | 0.3438 / 0.1809 px |
| `skimage.AffineTransform.estimate` | 3.8067 px | 15.584422 | 4.3521 / 3.5340 px |
| the identity (no fit at all) | 3.8067 px | 15.584422 | — |

Nothing is bold in the first or last column, deliberately: those are the two that look like a
ranking and are not one.

**The row that decides how this ticket is closed is the hand-rolled one.** That
Marquardt-Levenberg — written from the 1998 abstract and nothing else — lands 0.27 px from
TurboReg's landmarks and achieves a **lower** mean square than TurboReg's own answer does. So
the three answers are not ranked by quality; they are three points in a basin that moves 0.5%
over a quarter of a pixel.

Two things follow, and the second is the one to keep.

- **"Reproduce TurboReg's landmarks to N decimal places" is not a bar anyone can meet, and
  meeting it would not mean anything.** The landmark positions are weakly determined by this
  data. A port asserted on them would be asserted on the last two digits of a flat optimum.
- **The bar is the spot displacement**, and two candidates clear it outright — 0.079 px
  (`SimpleITK`) and 0.131 px (`cv2`) worst case over 199 real spot locations. For scale:
  `spotSigma` is 2.0 and `smFRETSpotFinder` samples the smoothed images at `(int)`
  coordinates, so neither can change a sampled pixel; 0.34 px — the hand-rolled fit — changes
  one only where a spot sits within 0.34 px of a pixel boundary.

> **Corrected at [#120](https://github.com/aseeber/PyFiji/issues/120): the second bullet's last
> sentence is wrong, and the px column is not a ranking.** *"Neither can change a sampled
> pixel"* is right about `spotSigma` and wrong about the sampled **coordinate**, which is what
> a sub-pixel map shift moves across an integer boundary. Measured on these same 199 spots:
> `SimpleITK` puts **11 of 199** on a different `(int)` than TurboReg's map does, `cv2` also
> **11**, and the hand-rolled fit **9** — so two readings 66% apart in px tie exactly in the
> unit a byte is in, and the worst candidate on px is the best on crossings. The px figures
> below stay as measured; what changes is that they are evidence *about* the bar and not the
> bar, which is now **188 of 199 on the same `(int)`** — see
> [`the-bar.md`](the-bar.md) §2. This section's own warning against ranking on the plateau was
> right and did not go far enough: the column does not merely fail to discriminate, it orders
> the candidates the other way.

### The recommendation is `cv2`, and the flatness is why the closest answer does not win

#84 asks for *"what in the Python stack computes the same thing — `skimage.transform` … is the
obvious candidate, `cv2` only if it must"*. `skimage` is ruled out on evidence: `estimate` is
not a fit and `warp` is not the same interpolation. That leaves the ticket's own fallback, and
**`SimpleITK` is not on the ticket's list at all** — so it wins only if it is measurably
better.

It is not, by this document's own argument. 0.055 px against 0.070 px, and 0.079 px of spot
displacement against 0.131 px, are two readings inside the plateau §4 exists to describe;
both are an order of magnitude below the pixel that either could move, and ranking on them is
the exact mistake this section warns against one paragraph earlier. **On the measurements that
discriminate, they tie**, and a tie goes to the ticket's ordering — which means `cv2`, a
dependency the ticket already priced, over one nobody has.

`SimpleITK` stays in the table for two reasons that are not "it came closest": it is a
**second, independent implementation of the paper's own criterion**, so its agreement with
`cv2` — which optimises something else entirely — is evidence about the objective rather than
about either library; and it is the answer if a later specimen turns out to have a deformation
where ECC's contrast invariance is wrong. The scipy-only fit is the third option, and the one
to take if a port would rather add nothing: 0.34 px, `numpy` and `scipy`, no new dependency.

Which of the three a port takes is the implementing ticket's call. What this one delivers is
that all three are inside the tolerance the consumer imposes, and that the ordering the ticket
stated does not have to be overturned to get there.

> **Settled at [#130](https://github.com/aseeber/PyFiji/issues/130): the port took `cv2`, and
> it lands on the bar exactly.** Stage 1 now runs `findTransformECC(MOTION_AFFINE)` on the two
> averaged planes and writes `_mapping.json`; `--compare`'s `fit` row reads **188 of 199**,
> which is the floor and not one spot above it. That is arithmetic rather than a close call —
> [`the-bar.md`](the-bar.md) §2 measured 188 *from* this candidate — so the reading to take
> from it is that the port has no margin, not that it nearly failed. The port's own answer is
> the fifth `fit` candidate in [`affine-fit-python.tsv`](affine-fit-python.tsv), read off the
> file it wrote and identical to the `cv2` row above to every printed digit, which is what
> says the recipe travelled into the port unchanged.

**The mean-square column is scored on one common objective and it is not TurboReg's.** Its own
crop, spline basis and mask are not reachable without reading its source, so a lower number
here says the landscape is flat and says nothing about whether TurboReg converged on its own.
That caveat is at the definition too, in `objective`'s docstring, because a column travels
away from its prose.

### Not `pystackreg`, for two reasons now

`pystackreg` is the obvious `pip install` and it is a port of TurboReg's own source. Using it
reaches the source by proxy, which is the one step [ADR 0019](../adr/0019-port-provenance.md)
§1 closes. It is named here rather than omitted, because an unnamed candidate reads as an
unexamined one — and §5 is the second reason.

### What the port needs, and what it costs

`cv2` and `SimpleITK` are both new dependencies of a size PyFiji has never taken. **That is not
this repository's decision**: the ported plugin is not part of PyFiji, and what it imports is
[`CONTEXT.md`](../../CONTEXT.md)'s **dependency** sense 2 — a port's runtime dependency,
declared by the port, missing one being a `ModuleNotFoundError` on the click. PyFiji's own
dependency list does not move because of this ticket, and neither does `tools/`'s: the survey
imports all four and `tests/test_affine_fit.py` imports none of them, asserting the committed
TSV instead, so the findings hold on a checkout that has installed nothing.

## 5. EPFL relicensed TurboReg to GPLv3+, and the route this ticket avoided stays closed

[`provenance.md`](provenance.md) §4 concluded that `imagej.net/plugins/turboreg`'s
`license-label: GPLv3+` was *"a site-template error"*, on the strength of `LICENSE.txt` and
`pom.xml` in `fiji/TurboReg` and `fiji-BIG/TurboReg`. **The label is correct and the conclusion
was wrong**, and the reason is a date rather than a misreading.

- The rights holder's own page, `bigwww.epfl.ch/thevenaz/turboreg/` §IX *Conditions of Use*,
  read 2026-08-08, is **GNU GPL v3 or later**, followed by the citation undertaking and the
  warranty disclaimer.
- Those last two sentences are **verbatim** the last two sentences of `LICENSE.txt`. So §IX is
  that file with the *"you must not transmit and distribute it without our consent"* sentence
  replaced by a GPL grant — one deliberate edit, not two unrelated texts.
- The change is dated by the Internet Archive: the page carries the old terms at
  **2023-03-19** and the GPL grant at **2023-07-14**.
- Both GitHub repositories were last pushed **2017-05-09** and their `LICENSE.txt` was added
  **2017-03-22**. They are mirrors that predate the change, and GitHub still reports
  `NOASSERTION` for each.

**This changes nothing about how #84 was worked, and it closes the source route twice over.**
GPLv3 is copyleft: a translation is a derivative, so a port derived from TurboReg's source
would have to ship under GPLv3 — and [#98](https://github.com/aseeber/PyFiji/issues/98) has not
decided where the ported plugin lives. So the reading route is now shut by a licence that
*permits* reading and constrains what may be done with the result, where before it was shut by
one that constrained reading. The published description plus measured output is the same answer
under both, which is why this section is a correction and not a re-plan.

Two consequences that are somebody else's:

- **`provenance.md` §4 needs the correction**, and it is made there in place rather than only
  here. Its §IX quotation of `LICENSE.txt` remains accurate about the repositories.
- **The citation obligation survives the relicensing** — §IX still carries it, and it still
  attaches to results rather than to code. `provenance.md` §4 already records that the Java
  plugin does not meet it.

## 6. The three ij1 details, and the plugin's own comment is misattributed

All three were already transcribed in `src/pyfiji/ij1/` before this ticket, by
[#86](https://github.com/aseeber/PyFiji/issues/86), [#92](https://github.com/aseeber/PyFiji/issues/92)
and [#95](https://github.com/aseeber/PyFiji/issues/95). What was missing was the measurement
that says so on this plugin's data.

### `convertToShort(false)` — the flag decides, and here is what it decides

`smFRETChannelMapper:184` converts TurboReg's float32 back with `doScaling` **false**.
Measured on the warped average source, side by side with the counterfactual:

| | min | max | mean |
| --- | --- | --- | --- |
| TurboReg's float32 (slice 1) | 0 | 52.107 | 17.076 |
| `convertToShort(false)` | 0 | **52** | 17.076 |
| `convertToShort(true)` | 0 | **65535** | 21477.0 |

`false` passes the value through and rounds it — `(short)(value + 0.5)`, round-half-up then a
truncating cast, so 52.107 becomes 52 and not by truncation. `true` multiplies the whole plane
by `65535/(max-min)` first, which is why its mean is four orders of magnitude out.
`pyfiji.ij1.type_converter.convert_float_to_short` is the transcription and carries the
citation. This is [ADR 0016](../adr/0016-jpeg-chroma-upsampling.md)'s neighbourhood as #84
says — one boolean, every pixel — and the survey's own `as_short_false` spells the two lines
out rather than importing PyFiji's, so the comparison does not depend on PyFiji being right
about the thing being compared.

### The `createOverlapMask` comment is a true observation with the wrong cause

> If you use 16 bit images they don't get auto-scaled when converted back from float32, but 8
> bit images do, why IDK. TurboReg, as used by smFRETChannelMapper splitImagePlut() method,
> converts images to float32 when it transforms them.
>
> — `smFRETSpotFinder.java:141-143`

The whole method was run on both bit depths with every step observable. **The float32 round
trip is innocent, and it is innocent by digest**: the 8-bit and 16-bit masks produce
*identical* TurboReg output (`7bdc5af1…`) and identical `convertToShort(false)` output
(`05df6db2…`). TurboReg does not care what type the TIFF it was handed was, and neither does
the converter — because `transformImagePlus` converts to 16-bit either way.

The scaling happens one line later, at `:157`:

```java
ImagePlus overlapSumImage = ImageCalculator.run(overlapImages.get(0), overlapImages.get(1), "add create");
```

The **untransformed** left half is still whatever the mask was created as, and the transformed
right half is now 16-bit. So on the 8-bit arm this is an 8-bit destination with a 16-bit
source, and `ByteProcessor.copyBits` passes `doScaling=true` — the source is rescaled by *its
own display range* before a single addition happens. Measured:

| | target | source | result | max | after `threshold(190)` + `multiply(1/255)` |
| --- | --- | --- | --- | --- | --- |
| 16-bit mask | 16-bit | 16-bit | 16-bit | 217 = 100+117 | 121 767 ones |
| 8-bit mask | 8-bit | 16-bit | 8-bit | **255**, saturated | 123 765 ones |

**1998 pixels disagree**, all in one direction, and they are the cubic-spline ring at the
warped mask's boundary. So the 8-bit arm is not obviously broken — it produces a two-valued
mask of about the right size — it is quietly wrong on 1.6% of the region, which is the kind of
wrong that survives a spot check. The plugin creates a 16-bit mask, so it takes the right arm;
the comment's remedy is correct and its reason is not.

This is [#86](https://github.com/aseeber/PyFiji/issues/86)'s finding arriving from the other
end. `image_processor.convert_to_byte`'s docstring already said it — *"an Image Calculator
whose destination is 8-bit scales its source by that source's display range — a value no
argument of the command mentions"* — written a map away from the plugin whose author could not
account for it.

### `threshold(190)` and `multiply(1.0/255.0)` are exactly the two integers the mask needs

`ShortProcessor.threshold` writes `(short)255` and not 65535, so `multiply(1/255)` gives
exactly 0 and 1 — measured on both arms, `distinct 2` with values `{0, 1}` in every case.
`pyfiji.ij1.short_processor.threshold` had already recorded why that matters: *"Had it written
65535 the next line would have produced 257."*

And the hazard beside it, from `image_processor.threshold`: `FloatProcessor.threshold` and
`ColorProcessor.threshold` are **empty bodies**. The plugin is one image type away from a
silent no-op — had `overlapSumImage` come back 32-bit, the threshold would have done nothing,
the multiply would have scaled the whole plane, and every mask would have been uniform with no
error anywhere.

### And the whole method runs in PyFiji with TurboReg removed

`overlap_mask` in `tools/affine_fit_survey.py` is `createOverlapMask:140-166` with
`turboreg_warp` in TurboReg's place and PyFiji's transcriptions everywhere else —
`image_calculator.run`, `image_processor.threshold`, `image_processor.multiply`,
`type_converter.convert_to_short`. Against ij1's own two masks:

| arm | disagreeing pixels | digest |
| --- | --- | --- |
| 8-bit | **0** | `5db3e0c8…`, ij1's exactly |
| 16-bit | **0** | `6029d3db…`, ij1's exactly |

Both arms, including the one that misbehaves. A port that reproduces only the correct arm has
not reproduced the plugin.

## 7. Two things that fall out, and one that was already promised

- **PyFiji's `ZProjector` reproduces ij1's average byte-for-byte on this specimen** —
  `838085c3…` for the 30-slice average and both halves after the split. So stage 1's
  preprocessing is not a port question at all; every line of `smFRETChannelMapper:213-132` that
  is not TurboReg's is already transcribed and now measured on the plugin's own data.
- **`saveTempImageFile` is gone, and it is gone by measurement rather than by design.**
  [`provenance.md`](provenance.md) §3 predicted it: the method exists only because TurboReg's
  API is `-file <path>`, and `turboreg_warp` takes an array. That retires the strictest licence
  chain of the four, and with it the five UUID-prefixed scratch TIFFs the plugin leaves in
  `%TEMP%` and never deletes.
- **`IJ.getDirectory("temp")` stops being a refusal on this path.** `CONTEXT.md`'s **Refusal**
  entry records that the smFRET port needs it twice and that
  `workingImagePathAndFileName` is a `final` field, so PyFiji's `NotTranscribed` would fire at
  *instantiation*. Both uses are TurboReg call sites. Neither survives.

## 8. What this does not say

- **It does not reproduce TurboReg's fit.** §4's candidates land near its answer on one
  specimen; none of them is TurboReg, and the flatness measured there means agreement on this
  data is not evidence of agreement on data with a larger or more structured deformation. The
  reference is one microscope's channel map.
- **It does not choose the port's registration library.** §4 measures three and prices them;
  which one a port takes is a dependency decision belonging to the port, and this repository's
  own dependency list is untouched.
- **It does not settle the mask's tie case.** No coordinate on this specimen lands on exactly
  .5, so `rint`'s half-to-even is unexercised.
- **§1 establishes the algorithm to the depth its *abstract* states, and no further.** The
  criterion, the optimiser family, the coarse-to-fine strategy and the spline basis are all
  named by published text; the pyramid's depth, the spline's degree at each level and what
  *"a new variation of"* changes in Marquardt-Levenberg are not. That is why §4's mean-square
  column says plainly that it is not TurboReg's objective, and why the hand-rolled fit is
  labelled a demonstration rather than a competitor. Closing that gap means reading the
  paper's body, which is available and was not needed — the measured route settled every
  question this ticket was asked.
- **The licence correction in §5 is #80's subject, not this one's.** It is recorded here
  because #84's constraint rests on it and a reader of that constraint deserves to know its
  premise moved. The correction is made in `provenance.md` in place, its evidence is four
  dated URLs rather than a committed reference row, and what it would change —
  whether the jar may be committed — is [#98](https://github.com/aseeber/PyFiji/issues/98)'s.
  Nothing in this ticket's deliverable depends on which reading governs.
- **It says nothing about the batch mode, the RGB arm, the bilinear transformation or any of
  the other four distortion types.** The plugin uses `-affine` twice and nothing else, and
  §1's reading stops where the plugin's use does.
- **It is not a reading of TurboReg's source, and that is a choice rather than a limit.** §5
  records that the licence which motivated the choice has changed, and why the choice stands.
