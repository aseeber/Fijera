# The third bucket is a test, and everything it selects turns out to be PyFiji's own

Findings from [What a plugin gets below the command level, where PyFiji has no
ImageProcessor at all](https://github.com/aseeber/PyFiji/issues/96), on
[map #77](https://github.com/aseeber/PyFiji/issues/77).

[#78](https://github.com/aseeber/PyFiji/issues/78) found that the map's rule — *look the
operation up in `command-inventory.tsv`; a row means file an issue, no row means `scipy`* —
is silent about **97 of smFRETanalyzer's 159 ij1 call sites**, because they go to `ij.*`
classes no menu row names. This ticket supplies the missing bucket.

**The rule is one question, and it splits in two.**

> **Does the mechanism decide a byte in an output the reference can check?**
> If yes, PyFiji builds it. If no, the port writes numpy.
>
> The test says **whether**. The existing two buckets say **who files it** — and every
> mechanism that passes the test has a PyFiji consumer already, because a byte in a file is
> something a user can reach without any plugin installed.

That second sentence is a prediction, not a summary of three cases; §6 says what would
falsify it.

Four things were measured to get here, and **three of #78's own conclusions do not
survive** them.

---

## 1. `fillOval` is `OvalRoi.getMask()` painted, so there is one mechanism and not two

Measured under the bundled JRE's `jjs` against `ij-1.54p.jar`, with no Fiji running —
`docs/agents/measuring.md`'s third technique. For each box, `ByteProcessor.fillOval` at
colour 255 was compared pixel for pixel against `new OvalRoi(x,y,w,h).getMask()` placed at
the same origin:

| box | identical | pixels |
| --- | --- | --- |
| `fillOval(3,3,5,5)` | yes | 21 |
| `fillOval(3,3,7,7)` | yes | 37 |
| `fillOval(2,2,9,9)` | yes | 69 |
| `fillOval(4,4,3,3)` | yes | 9 |
| `fillOval(3,3,4,4)` | yes | 12 |

So the drawing method decomposes into exactly the mask
[`plugin_filter_runner.mask_of`](../../src/pyfiji/ij1/plugin_filter_runner.py) refused by
name for `SUPPORTS_MASKING`, and which
[`polygon_filler.py`](../../src/pyfiji/ij1/polygon_filler.py) says in its own header it does
**not** settle. One mechanism serves both, and the plugin is not its first customer.

> **SHARPENED (#121), and the conclusion survives.** Reading the method showed the fill is not
> this mask *painted*: `ImageProcessor.java:1338-1343` is
> `new OvalRoi(...).getPolygon()` → `fillPolygon`, and `getPolygon` (`OvalRoi.java:325-333`)
> is `getMask()` traced by `Wand.autoOutline`. So the route is mask → wand → `PolygonFiller`,
> three mechanisms PyFiji has, and the table above is the measurement that the round trip
> returns its own input. *"One mechanism, not two"* is right and is now a **measured fixed
> point** rather than a structural identity — which matters for the next box, not this one:
> a box that broke the round trip would break the fill and leave the mask correct.

## 2. #78's `skimage` claim is false, and the real hazard is half a pixel

#78 wrote that ij1's oval rasterisation and `skimage.draw.disk` *"will not agree at the
boundary, and every disagreement is a spot that appears or vanishes"*, concluding *"this
one needs ij1's own algorithm, not a substitute"*.

`OvalRoi.getMask()` was swept for **153 boxes** — every square `d×d` for `d` in 1..21, and
every oblong `w×h` for `w≠h` over 1..12 — and compared against the plain analytic ellipse

```
(y − cy)² / (h/2)²  +  (x − cx)² / (w/2)²  ≤  1
```

which is precisely the predicate `skimage.draw.disk` and `skimage.draw.ellipse` implement.

| centre | boxes disagreeing |
| --- | --- |
| `cx = (w−1)/2`, `cy = (h−1)/2` | **0 of 153** |
| `cx = w/2`, `cy = h/2` | **21 of 21 squares**, by 1 to 29 pixels |

**There is no ij1 algorithm to transcribe.** There is one convention, it is off by a fixed
half pixel if you take the box's geometric middle instead, and that reading is the one
[ADR 0007](../adr/0007-image-data-model.md) §6 invites — *"for area ROIs an integer
coordinate is the pixel's top-left corner"*. On the plugin's own `2r+1` spot at r=3 the
wrong centre costs **9 pixels**, on each of #79's **199** spots, in a mask whose values
decide which molecules reach `.traces`.

That the oblong half agrees too is what makes it an **ellipse** rule rather than a disc
rule, and therefore what makes the caller supply a bounding box rather than a radius.

The sweep is `tools/oval_mask_reference.js` → `oval-mask.tsv`, read back by
`tests/test_oval_mask_reference.py`. **What it cannot check** is whether the predicate is
`≤ 1` or `< 1`: the equality case needs the boundary through a pixel centre, and along
either axis that centre sits at `(d−1)/2 ± d/2`, a half-integer for every integer box. Both
readings agree on all 153. That is pinned by a test rather than fixed, because fixing it
would mean inventing a box ij1 has no caller for.

> `skimage` is **not installed** in this venv and is not a dependency, so its documented
> predicate was computed directly rather than called. The claim above is about the rule the
> library implements, not about a run of the library.

> **BUILT (#121).** [`oval_mask.py`](../../src/pyfiji/ij1/oval_mask.py) is the module, and
> reading `OvalRoi.getMask` to write it sharpened one sentence above. *"There is no ij1
> algorithm to transcribe"* is right about the **rasterisation** and the method is still
> worth citing line by line, because the centre convention is not a remark about the code —
> it is `a2` being computed on `:409` and `a -= 0.5` landing on `:410`, one line apart and
> in that order. A transcription that reordered them would be wrong and would still look
> like the formula above.
>
> Two references now say so from different doors: `oval-mask.tsv`'s 153 boxes through
> `OvalRoi.getMask()` directly, and `pfr-trace.tsv`'s `oval` row through
> `imp.getMask()`/`ip.setRoi(roi)` into `run(ip)`. The second is what
> `plugin_filter_runner.mask_of` is asserted against, and lifting its four held rows took
> `pfr_survey.py --compare` from 1781 compared cells to **1857, still 0 disagreeing** —
> including `write masking`'s output digest, which is `SUPPORTS_MASKING`'s reset end to end.

## 3. There is no oval and no rounded rectangle in the overlay — 199 plain green boxes

#78 lists the mechanism as `Overlay` + `Roi(x, y, w, h, cornerDiameter)` + `setStrokeColor`,
and #96's own body repeats that PyFiji has *"no rounded-rect constructor"*.

The 199 ROI blobs were decoded straight out of `_spotf_qc_image.tif` from #79's run:

| header field | all 199 blobs |
| --- | --- |
| stored type | **1 — rectangle** (not 2, oval) |
| ~~`roundedRectArcSize`~~ | ~~**0**~~ — **wrong, it is 8; see the correction below** |
| bounds | 8×8 |
| strokeColor / fillColor | `0xff00ff00` / `0x00000000` |
| version | 228 |
| options | 128 |

`cornerDiameter` is passed as **zero**, so the call is a plain `Roi(x,y,w,h)` — which
PyFiji's `Roi` dataclass already is, `stroke_color` field included. **No `corner_diameter`
field is needed and no `OvalRoi` object is needed**; the oval survives only as §2's mask,
which is drawn into pixels and never becomes a `Roi` at all.

This is the one place the two uses of "oval" in #78's table were the same word doing two
jobs: the spots are *drawn* as ovals into a mask and *outlined* as rectangles in an overlay.

> **CORRECTION ([#123](https://github.com/aseeber/PyFiji/issues/123)): the arc size is 8, the
> constructor is the `double` one, and the paragraph above is wrong about both.**
>
> `getSpotOverlay` calls `ij/gui/Roi.<init>(DDDDI)` — read off `smFRETSpotFinder.class`'s
> constant pool, since the jar ships no sources and the bundled JDK is a JRE — with
> `(x+0.5-size, y+0.5-size, 2*size, 2*size, (int)(2*size))`. So `cornerDiameter` is **8**,
> not zero, and the `double` constructor sets `subPixel` (`Roi.java:183-187`), which is what
> puts four float32s at 18..33 and the **128** in the options word this table did record.
> `Roi.corner_diameter` and `Roi.sub_pixel` both exist now, and `roi.of_doubles` is that
> constructor.
>
> Nine of the 128 bytes. `roi-encoder-reference.tsv`'s `spotbox` row is ij1's own answer and
> `rect8` is the plain-int control this paragraph describes: the two agree on stored type, on
> bounds, on the stroke colour and on every field a reader would list. A port built from the
> sentence above writes a blob that decodes to the right rectangle, and
> `_spotf_qc_image.tif`'s digest is red with nothing naming why.
>
> **The rest of the table held**, and the shape of the miss is worth keeping: the wrong cell is
> the one that read **zero**, which is also what a decoder reading the wrong offset returns.
> A zero deserves more suspicion than any other value. See [`roi-encoder.md`](roi-encoder.md) §2.

## 4. The stage-2 → stage-3 contract is a number-formatting rule

`hel1_spotf_spots.csv`, 4144 bytes, is the file stage 2 writes with `ResultsTable.saveAs`
and stage 3 reads with `open2`. Measured:

- **CRLF** line endings, trailing newline
- header `x,y,snr,prominence` — **no row-number column**, so `showRowNumbers` is off
- `x`, `y`: **199 of 199 written bare**, no decimal point
- `snr`, `prominence`: **199 of 199 at exactly 3 decimal places**, trailing zeros kept
  (`1.870`)

That is `ResultsTable`'s auto-format rule — an integral value goes through `d2s(n, 0)`,
everything else at the table's precision. A port reaching for `f"{v:.3f}"` writes `35.000`
and loses the file at row 1, column 1. What decides bytes here is the formatting, the CRLF
and the absent row-number column; the *window* decides nothing, which is why #96 builds
**the format** and not the class.

> **Built, and the rule has a second half this paragraph could not see**
> ([#122](https://github.com/aseeber/PyFiji/issues/122)). *"An integral value goes through
> `d2s(n, 0)`"* is right about `x` and `y` and **wrong about this very file's row 24**,
> where `prominence` holds exactly 2.0 and is written `2.000`. The auto rule is a **column**
> flag, not a per-value one: `addValue` pins a column to `precision` the first time a
> non-integral value arrives in its first 24 rows (`:214-216`) and every later value in
> that column — integral or not — prints at that precision. `setValue` pins with no such
> guard (`:587-588`). So a port that took this paragraph literally loses the file 24 rows
> later instead of at row 1, which is the harder failure to find.
>
> Everything else here held. `d2s` has four boundaries — the `HALF_UP` at index 0 alone,
> the small-value arm below `1/10^places`, the `>999999999999` cutover, and `n()`'s
> saturating Java `(int)` cast — all measured in
> [`results-table.md`](results-table.md) and every row of `results-table.tsv`, and the
> committed file is a **fixed point** of `open`-then-`saveAs` through both ij1 and
> `src/pyfiji/ij1/results_table.py`.

## 5. Two hazards #78 raised that dissolve, and the reason each one does

**`getValue` is not `getPixel`** — #78's sharpest warning, and rightly: on a
`FloatProcessor` `getPixel` returns the float's bits, `getValue` returns the float, and
smFRETanalyzer's author left the wrong one commented out two lines below the right one, a
factor of ~10³⁸ apart and silent.

It has no referent in Python. A `float32` ndarray has no bit-reinterpreting accessor to
pick wrongly — `arr[y, x]` is the value, and getting the bits takes a deliberate `.view()`.
The trap is a property of ij1's two-accessor API, not of the arithmetic, so it leaves with
the API. **This is the clearest case of the test doing its job**: 52 of the 97 sites are
accessors, they decide no byte a numpy read would decide differently, and reproducing them
would import a hazard along with them.

**`IJ.getDirectory("temp")`** — #78 called it *"the cheapest unblock on this page"*, needed
twice for TurboReg's scratch files, and it is still a named refusal in
[`ij.py`](../../src/pyfiji/ij1/ij.py)'s `_UNBUILT_ARMS`. It is now needed **zero** times:
[#119](https://github.com/aseeber/PyFiji/issues/119) established that the port *replaces*
TurboReg rather than calling it — TurboReg is #79's **reference** dependency, never the
port's — and [#80](https://github.com/aseeber/PyFiji/issues/80) established that
`saveTempImageFile` is not ported at all. Both call sites belong to code that does not
travel. The refusal stays, and stops being on this map's critical path.

## 6. The residue is three things, and none of them is plugin-specific

| to build | what a byte depends on it | non-plugin consumer refusing **today** |
| --- | --- | --- |
| ~~[`oval_mask`](https://github.com/aseeber/PyFiji/issues/121) (§2)~~ **built** | `_spotf_masks.tif`, and the 199-row spots CSV through it | ~~`plugin_filter_runner.mask_of`~~ — it answers, and the four reference rows it held are compared |
| ~~[`results_table`, the **format**](https://github.com/aseeber/PyFiji/issues/122) (§4)~~ **built** | `_spotf_spots.csv`, 4144 bytes | ~~`maximum_finder`~~ — its `LIST`/`COUNT` refusal is now `Analyzer`'s displayed table and `rt.show`, not the format |
| [`RoiEncoder`](https://github.com/aseeber/PyFiji/issues/123) | 199 blobs in `_spotf_qc_image.tif` | `file_saver` — on the **already-built** `File ▸ Save As ▸ Tiff...` row |

`RoiEncoder` is the one #78's census could not have found, because **the plugin never calls
it**: `FileSaver` calls it on the plugin's behalf at `:117-118`, and
[`file_saver.py`](../../src/pyfiji/ij1/file_saver.py) refuses it by name —

> *"an image carrying a selection or an overlay is refused rather than saved without it: a
> TIFF that silently lost its ROI is the failure a writer must not have."*

That refusal is right, and it means stage 2 **cannot finish today** rather than finishing
with a cosmetic loss. It is also the case that forces the test to be about the byte rather
than the call site: scoping the bucket to what the plugin names would have left a
documented output file 199 ROIs short, discovered at the port's first run.

**What would falsify §0's prediction**: a mechanism that passes the output-byte test and
has no PyFiji consumer — an ij1 class that writes a file no PyFiji row can produce. None of
the 26 is one. If the port later meets one, that is the case where the third bucket really
does open a new category, and the entry belongs on the map rather than in the ordinary
queue.

## 7. What #78's "PyFiji today" column got right, and what has expired

Three of its seven cells were true when written and are not now — the rows landed while #96
sat blocked on #79.

| mechanism | #78 said | measured at #96 |
| --- | --- | --- |
| `ImageProcessor` | "nothing" | `image_processor.py`, a **frozen** `Plane` value object; `threshold(int)`, `multiply` and `convertToShort` all built (#95) |
| `ImageStack` | "no `image_stack.py`" | `image_stack.py`, `Stack` with `add_slice`/`size`/`get_processor` (#88, #91) |
| `Overlay` | "no `Overlay` container" | `overlay.py` exists and **confirms** #78: an overlay *is* a plain list of `Roi`, ADR 0007 §6 |
| `ResultsTable` | "nothing" | nothing at #96; `results_table.py` since #122, and the three docstrings that named its absence are re-pointed |
| `IJ.handleException` | none | still none, and it fails the test (9 sites, no bytes) |
| `IJ.getDirectory("temp")` | refused | still refused, and no longer needed — §5 |
| `Roi(…, cornerDiameter)` | no constructor | not needed — §3 |

`Plane` being **frozen** is the part that matters for the contract: ADR 0007 declined an
`ImageProcessor` object outright, and `image_processor.py` says so in its own header —
*"no ROI, no mask, no snapshot, no threshold, no interpolation, no drawing and no mutation
of its own metadata"*. Nothing in #96 reopens that. `oval_mask` returns a **mask**, which is
what `PolygonFiller` already established a rasteriser returns here, and the caller applies
it with numpy.

## 8. What this does not decide

**Whether the three tickets get built.** They are ordinary `ready-for-agent` PyFiji issues
in whichever milestone takes them, exactly as #78's eleven were, and
[#83](https://github.com/aseeber/PyFiji/issues/83)'s *"the port waits on them or does not"*
governs. The difference from #78's eleven is that `RoiEncoder` blocks stage 2 outright, so
here "waits" means the map's destination waits.

**What a `ResultsTable` window looks like.** Out of scope by §4: the window decides no
bytes. It stays with the log-window patch in the map's fog, which is the other host surface
PyFiji has none of. **#122 built the format and left that line exactly where it was**, and
in doing so made it the *whole* of what `Find Maxima`'s `List` and `Count` rows are missing
— so the fog now has a named PyFiji consumer waiting on it rather than only a plugin.

**Non-square `fillOval` in a caller.** §2 swept oblong boxes so the rule is checked rather
than extrapolated, but nothing in this repo draws one, so the rule's generality is
*measured* and not *exercised*.
