# `Image ▸ Stacks ▸ 3D Project...` — the row runs, and the three axis arms do not agree about where the volume ends

[#376](https://github.com/aseeber/PyFiji/issues/376). `ij.plugin.Projector`, 870 lines, one
row, and the largest pixel-producing backlog row left after `ij.plugin.Slicer`. It runs:
**2,124 reference cells over 59 clicks, 2,052 compared, 2,052 agree, 0 disagree, 72 gated**
on two named absences that no default click reaches.

Everything below is measured. `tools/projector_reference.js` is ij1 measuring itself under
`jjs -cp ij-1.54p.jar` with no Fiji running and no preferences loaded;
`docs/wayfinder/projector-reference.tsv` and `-env.tsv` are what it wrote;
`tools/projector_survey.py --compare` diffs PyFiji against it cell by cell, and
`tests/test_projector.py` is the suite. `src/pyfiji/ij1/projector.py` is the module.

Two of the findings are **defects in ij1 that a faithful port has to reproduce**. Both are
transcribed rather than repaired, and the suite scores the repair a reader would supply.

## 1. A one-slice volume divides by zero, and each arm needs a different input to do it

`doOneProjectionX:508-509` and `doOneProjectionY:608-609` take the z range off the
**projection's own size**:

```java
zmax = zcenter + projheight/2;      // X
zmax = zcenter + projwidth/2;       // Y
```

`doOneProjectionZ:704-705` takes it off the **slice count**, and the two lines it replaced are
still there above it, commented out:

```java
//zmax = zcenter + projwidth/2;
//zmin = zcenter - projwidth/2;
zmax = (int)((nSlices-1)*sliceInterval+0.5) - zcenter;
zmin = -zcenter;
```

All three then divide by `zmaxminuszmintimes100 = 100*(zmax-zmin)` in every depth-cueing
expression. The volume's depth is zero for a one-slice volume, so the Z arm collapses on the
plainest input there is: **one slice and `zmax == zmin`.**

The same 4×4 single image, the same option string, three axes:

| options | outcome |
| --- | --- |
| `total=0 rotation=0` (Y, the default) | `Projections of one`, 4×4, `out.range1` 0/26 |
| `axis=X-Axis total=0 rotation=0` | the same image, bit for bit — `out.md5` `a595bb…` |
| `axis=Z-Axis total=0 rotation=0` | **`java.lang.ArithmeticException`** |
| `axis=Z-Axis interior=0 total=0 rotation=0` | `Projections of one`, 4×4, `out.range1` 0/30 |

The fourth row is what says the divide is the depth cue and not the axis: `interior=0` makes
`depthCueInt` 100, `:766`'s `DepthCueIntLessThan100` false, and the same Z-axis click on the
same image produces pixels.

### And the first draft of this section was wrong about X and Y

It said only the Z arm could collapse, because `projwidth` and `projheight` are at least the
selection's own width and height. They are — and the halves are **integer** halves, so 1 halves
to 0 and the range collapses anyway. Measured, on the same single image:

| selection | axis | outcome |
| --- | --- | --- |
| one pixel tall | X | **`java.lang.ArithmeticException`** — `projheight` is `(int)(sqrt(1+1)+0.5)` = 1 |
| one pixel tall | Y | fine, a 4×1 projection — the Y arm measures `projwidth` |
| one pixel wide | Y | fine, and the projection is **2** wide of a 1-wide selection |
| one pixel tall, seven slices | X | fine, `projheight` is 7 |

The third row is the one to keep. `:333-334` bumps an odd `projwidth` to the next even number
and leaves `projheight` alone, with no comment for either half — and **that bump is what stops
the Y arm collapsing**, which is visible in the output being one pixel wider than the selection
it came from. `projector._even_width` is the seam; deleting it moves **123 cells**, the largest
of the nine mutants, because every specimen here has an odd `projwidth` before the bump.

`env.cases.threw` is **2** over 59 clicks: the Z arm on a plain single image, and the X arm on
one with a degenerate selection.

`projector._z_extent` is the pair of lines as its own function — the seam this module adds to
ij1's shape, for `slicer._is_ortho`'s reason, because a decision spelled inside a triple loop
that also writes a plane cannot be mutated on its own. Replacing it with the commented-out
reading (`zcenter ± projwidth/2`, the one X and Y still use) moves **7 cells**.

## 2. `doHyperstackProjections:177` puts a one-based frame into a zero-based loop

```java
int f1 = 0;
int f2 = imp.getNFrames()-1;
...
if (!allTimePoints)
    f1 = f2 = imp.getFrame();                                     // :177
...
    ImagePlus impD = (new Duplicator()).run(imp, c+1, c+1, 1,
                         imp.getNSlices(), f+1, f+1);              // :189
```

`f` is zero-based everywhere else — `f1` starts at 0, `f2` at `getNFrames()-1`, and `:189`
adds one to reach ij1's one-based frame. `getFrame()` is already one-based. So with *All time
points* off the row projects the frame **after** the current one.

Measured over `hyz1`, a 1 × 3 × 2 hyperstack sitting at frame 1:

| click | `out.n` | `out.range1` of plane 1 |
| --- | --- | --- |
| `total=0 rotation=0` | 1 | **0/99** |
| `all total=0 rotation=0` | 2 | **0/55** |

The all-time-points drive builds frame 1 first (`:204`'s `f==0` arm), so its plane 1 is frame
1 and reads 0/55; the ordinary click reads 0/99, which is frame 2. The `hyper` group carries
the rest of the evidence — `getFrame` is 1, `dup.md5` for frame 1 agrees between the two
ports, and `dupNext.md5` is what the click actually projected.

**And the defect is invisible exactly where a user is most likely to look.**
`ImagePlus.getStackIndex` clamps `frame>nFrames` to `nFrames`
(`ImagePlus.java:1917-1928`), so on the **last** frame the off-by-one asks for one past the
end and gets the last frame back: `dupOverIsLast` is `true` for every hyperstack specimen.
`projector._first_frame` is the seam; subtracting the 1 a reader would supply moves **2
cells**.

## 3. `/BIGPOWEROF2` is a signed Java divide, and half of every volume is on the wrong side of it

Twelve divisions in the three arms take a numerator that goes negative — `ycostheta` is
`(top-ycenter-1+j)*costheta` and `costheta` is negative past 90°, and the coordinate offsets
are negative for the half of the volume above the axis of rotation. Java truncates toward
zero; Python's `//` floors, which is one *less* for a negative quotient with a remainder.

A port that spelled `//` here would be wrong on that half and right on the other, which is the
shape of bug a symmetric specimen hides. `projector._idiv` is the divide, and a floor-dividing
mutant of it moves **11 cells**.

The same function is where the one-slice Z case throws: **the zero divisor is a case there and
not a caller's error**, which is where it differs from `float_processor.java_int_div`. A mutant
that answers 0 for a zero divisor instead of raising moves **2 cells** — the two
`ArithmeticException`s of finding 1.

## 4. A line selection projects the whole image

`doProjections:303` reads `ip.getRoi()`, and that rectangle was installed by the getter one
line earlier: `ImagePlus.getProcessor()` does `ip.setRoi(roi.getBounds())` **only for an area
selection** and `ip.resetRoi()` otherwise (`ImagePlus.java:975-979`). So a rectangle and an
oval crop the volume and a **line** does not — the projection is of every pixel, and the
selection is left on the source untouched.

`projector._processor_roi` is where that getter's side effect lives on this side, for
`duplicator._processor_roi`'s reason. A mutant that reads the bounds unconditionally moves
**5 cells**.

## 5. The depth cue looks like it wraps and the geometry says it cannot

Every cued store is a `(byte)` cast of `depthCue*p/100 + (100-depthCue)*p*(zmax-znew)/(100*(zmax-zmin))`,
and nothing clamps `znew` into `[zmin, zmax]`. The obvious reading is that a voxel rotating
past the near face drives the sum past 255 and the cast keeps the low eight bits.

**It cannot happen.** The z extent of a rotated `d × w` rectangle is `(d|cos| + w|sin|)/2`,
whose maximum over all angles is `sqrt(d² + w²)/2` — and `projwidth` is
`(int)(sqrt(d² + w²) + 0.5)` rounded up to even, so `projwidth/2` bounds it at every angle. X
is the same statement in `projheight`; the Z arm compares the **unrotated** `z` against a
range built from the same slice count.

So a clamping mutant of `projector._byte` moves **0 cells of 2,052** — which covers all three
arms, because the mutant is over the whole table — and a search over 660 volume shapes
(`w` 3..12 by `h` 3..8 by `n` 2..12) at every 5° found no `znew` outside `[zmin, zmax]` in the
Y arm's own arithmetic. The claim here started as
*"the brightest, nearest voxel can come out black"* and is written down as what the search
says instead. An identity mutant of `_short` also moves 0: no z coordinate in this reference
reaches 16 bits.

## 6. What the counting of angles does

`:282-300` walks the angles to count them rather than dividing, and three of its four repairs
are measurable off `out.n`:

| options | `out.n` | why |
| --- | --- | --- |
| `(none)` — `total=360 rotation=10` | 36 | 37 counted, then `:296-297` drops the one that overshot |
| `total=350 rotation=10` | 36 | 36 counted and no overshoot, so the same answer by the other road |
| `total=90 rotation=0` | 19 | `:282-283` repairs a zero increment to 5 |
| `total=30 rotation=-10` | 4 | `:284-285` and `:300` — a negative increment counts the same and steps the other way |
| `total=0 rotation=0` | 1 | `:288-289` |

The first two are the pair worth keeping: **360° at 10° and 350° at 10° produce the same
number of projections**, because the decrement exists to drop the frame that would repeat 0°.

## 7. Three smaller ones, each with its citation

* **`allocateArrays:461` reads the field `imp` where `doProjections:263` reads its
  parameter.** The parameter shadows the field, and `allocateArrays` has no parameter — so
  `:463`'s `getColorModel()` is the **original** image's on every path where the two differ,
  which is the hyperstack arm's `Duplicator` copy and the RGB arm's three channels. For RGB
  `:464` throws it away again, so the mismatch is only reachable through a hyperstack.
* **`showDialog:152-161` writes all ten statics on every click.** There is no `!macroRunning`
  arm, where `Slicer.showDialog:328-333` has one — so a scripted 3D Project leaves the dialog
  remembering what the script used, and the reference's `source` group carries all ten
  `.after` values for every one of the 59 clicks.
* **`showDialog` does not negate a negative `pixelDepth`**, where `Slicer.showDialog:263-264`
  does. The `negdep` recipe is what measures it: `sliceInterval` is -1.4 and the depth
  arithmetic runs on it. A `Math.round` mutant of `_round_half_up` moves **2 cells**, and both
  of them are that case — `(int)(-0.7+0.5)` is 0 and `Math.round(-0.7)` is -1.

## What is not built, and why no click reaches it

Two named absences, 36 cells each:

* **`RUN_THREE_ABSENT`** — `zScale:786-787`'s `IJ.run(imp, "8-bit", "")`, the three-argument
  static this tree has never held (`channel_splitter.py:116` is where the sentence was
  written). It is behind two conditions at once: *Interpolate* ticked over a slice spacing
  above 1, **and** a 16- or 32-bit source. The `z8 depth interpolate` case walks past it and
  `zScale` finishes; the `z16 depth interpolate` case is the one gated.
* **`TO_HYPERSTACK_ABSENT`** — `doHyperstackProjections:220`'s
  `HyperStackConverter.toHyperStack`, which `hyper_stack_converter` leaves out because it
  reads `ImagePlus.getLuts` (`HyperStackConverter.java:87`), an accessor no file of this tree
  holds. It is behind `:219`'s `getNChannels()>1`, so the single-channel hyperstack projects
  end to end and the two-channel one stops.

Neither is on the plain click, on any of the three axes, on any of the three methods, or on
any of the depth-cue, opacity, transparency, selection or calibration cases. **The row runs.**
