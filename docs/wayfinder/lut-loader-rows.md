# Fourteen rows, thirteen committed palette digests, and a 224-byte file that skips every reader

`ij.plugin.LutLoader` backs fourteen rows — thirteen of `Image ▸ Lookup Tables` and
`File ▸ Import ▸ LUT... ` ([#372](https://github.com/aseeber/PyFiji/issues/372)). All
fourteen run as of that ticket, the module declares **no mechanism**, and no Fiji was
launched.

**Fourteen discharged rows for one module is the widest ratio `tools/port_barrier.py`'s pin
list records**, and it is the mirror of the ticket before it: #358 was two modules for one
row. It is not a record for the port — `ij.plugin.filter.ImageMath` put the same fourteen
rows onto `runs` out of one module at #307, before that list existed, and #147's
`SimpleCommands` took 24 rows out of `NotBuilt` with one module while leaving twenty of them
refusing. What this ticket has that neither of those does is that **every** row it touched
runs: the fall in `BACKLOG_ROWS` ties #307's fourteen and leaves no residue where #307 left
three.

Two findings, and the second is the one a careful reader would have got wrong.

* **The palettes were already graded.** Thirteen cells of
  `docs/wayfinder/command-effects.tsv` carry a sha256 over the whole 768-byte palette each
  row installs, so the arithmetic of `fire`, `ice`, `spectrum`, `3-3-2 RGB`, the six
  primaries and `redgreen` was checked against a measurement **before the module existed**.
  All thirteen agreed on the first run.
* **The fourteenth row's measured cell needs no LUT reader at all.** Its evidence is an
  error message, and the reason is a file *length*: 224 bytes trips a gate that skips all
  three parse attempts, including the one arm PyFiji does not have. §4.

## 1. What the reference said before anything was transcribed

`command-effects.tsv:248-261`, thirteen rows at the invariant tier. Every cell is the same
two terms, and one of them is missing from one row:

| label | arg | `after_a` and `after_b` (identical) |
| --- | --- | --- |
| `Fire` | `fire` | `img.lut=256:ecbe72a1; img.thr=none` |
| `Grays` | `grays` | `img.thr=none` |
| `Ice` | `ice` | `img.lut=256:aa62a7f7; img.thr=none` |
| `Spectrum` | `spectrum` | `img.lut=256:a9c443c5; img.thr=none` |
| `3-3-2 RGB` | `3-3-2 RGB` | `img.lut=256:055cbbf3; img.thr=none` |
| `Red` | `red` | `img.lut=256:42d2067b; img.thr=none` |
| `Green` | `green` | `img.lut=256:3b2207c9; img.thr=none` |
| `Blue` | `blue` | `img.lut=256:a9c3e468; img.thr=none` |
| `Cyan` | `cyan` | `img.lut=256:c08291e0; img.thr=none` |
| `Magenta` | `magenta` | `img.lut=256:d39bb724; img.thr=none` |
| `Yellow` | `yellow` | `img.lut=256:7a894a44; img.thr=none` |
| `Red/Green` | `redgreen` | `img.lut=256:5866f9ce; img.thr=none` |
| `Invert LUT` | `invert` | `img.lut=256:6791bece; img.thr=none` |

`command_survey.lut_string` is `getMapSize()` then a digest over **256 reds, then 256
greens, then 256 blues** — planar, not interleaved — so eight hex characters pin all 768
bytes. There is no near miss for a sha256: a palette either is ij1's or the cell fails.

**`Grays` is the sharpest row in the table and it says nothing.** Its cell has no `img.lut`
term, which is the reference recording that the palette this row installs is *byte
identical* to the grey ramp both specimens already carried (`256:f3a25aa9`, the `obs`
before-side). A silent key is also what an unread key looks like, so
`tests/test_lut_loader.py` asserts it from both ends.

Three keys are in **no** cell and each is evidence:

* **`img.px`** — a palette is a display change and not a conversion. That is the whole
  difference from `Apply LUT` (`:249`), whose cell moves the pixels because it bakes the
  ramp into the bytes.
* **`img.dmin`/`img.dmax`** — and specimen b is a 16-bit image sitting at 60000..65535.
  §3 is why that absence took a line of code to reproduce.
* **`img.prop`** — `saveLUTName` writes `LUT.nameKey` on every applied palette, and no
  committed cell can see it. `command_survey.prop_string` digests
  `ImagePlus.getProperties()`; `setProp` writes `imageProperties`. Two stores, one of them
  invisible to the reference.

## 2. Thirteen palettes and one that is not ij1's arithmetic

Twelve of the thirteen are ij1's own loops and arrays, and the digests catch three things a
rewrite gets wrong:

* **`redGreen`'s top half wraps.** `greens[i] = (byte)(i*2)` for `i` from 128 runs `i*2`
  from 256 to 510 and keeps the low eight bits, so the green ramp **restarts at 0** at entry
  128 and climbs to 254. A clamp would give the top half a solid green and `256:5866f9ce`
  says otherwise.
* **`interpolate` truncates and does not round**, and its `i2` clamp makes the palette end
  flat rather than extrapolate: `if (i2==nColors) i2 = nColors-1`, so the last block reads
  its last control point twice. It runs in `double`, not `float` — `scale` is a `double`
  division — and it is what stretches `fire`'s and `ice`'s 32 entries over 256.
* **`rgb332` masks after shifting.** `(byte)((i<<3)&0xe0)` needs the shift to happen in
  something wider than a byte or the bits the mask is about to keep are already gone.

**`spectrum` is the JDK's, not ij1's.** `Color.getHSBColor(i/255f, 1f, 1f)` (`:232`), so the
palette comes out of `java.awt.Color.HSBtoRGB` and the transcription is a JDK one — the
census rule (`ij1/__init__.py`) puts one module per upstream file, and three modules already
name a target that is not ij1: `awt_image.py`, `java_random.py` and `strict_math.py`. It
lives in `lut_loader._hsb_to_rgb` rather than in a fourth — a `java_color.py` holding a
single expression for a single caller — and the module says that a second caller is the
trigger to move it rather than to copy it.

**And the precision claim about it was wrong the first time it was written.** The module
docstring said single precision *"is what decides two of the entries"*, with nothing
measured behind it. It decides none: with saturation and brightness both `1f` the six cases
collapse to `p=0`, `q=1-f`, `t=f`, the operands are exact multiples of a 255th, and a
double-precision wheel agrees on all 256 entries. `np.float32` is faithfulness to
`HSBtoRGB`, not a byte — measured, in
`test_spectrum_is_the_jdks_hue_wheel_and_double_precision_would_have_done_too`.

## 3. `setColorModel`'s fifth statement is `img.thr=none`, and the range had to be carried

Nothing in `LutLoader` touches a threshold, and all thirteen cells clear one. The clear is
five lines away, in `ImageProcessor.setColorModel`:

    this.cm = cm;
    baseCM = null;
    rLUT1 = rLUT2 = null;
    inversionTested = false;
    minThreshold = NO_THRESHOLD;          // :196

`image_processor.set_color_model` is that method, and it takes an `ImagePlus` because
ADR 0007 gave the palette **two** stores: `color_model` is what the canvas draws through and
`luts[c]` is what a saved TIFF and `is_inverted_lut` read. `thresholder` and `new_image`
already wrote both by hand; this is the pair in one place.

**The display range is a divergence, in service of a line ij1 does not have.**
`LutLoader.showLut:135` is a *commented-out* `ip.setMinAndMax(ip.getMin(), ip.getMax())` —
commented out because an ij1 processor keeps its range in fields of its own that a new
colour model does not touch. PyFiji keeps the range **on** the `Lut`, so installing a bare
`Lut(palette)` would silently reset it. Carrying it across makes the two agree, and specimen
b is the measurement that says it must: a 16-bit image at 60000..65535 whose thirteen cells
carry neither range term after the palette changed.

## 4. The fourteenth row: 224 bytes, and every reader skipped

`command-effects.tsv:50`'s cell is a refusal:

    wins=Results|Log; log=LUT Reader: This is not an ImageJ or NIH Image LUT, a 768 byte  \n
        raw LUT, or a LUT in text format. \n   \n <tmp>/o.tif \n

The harness answers every file dialog with `path=<W>/o.tif` (`command_effects.js:517`), an
8x8 8-bit TIFF written once by `:1970-1979`. It is **224 bytes**. Walk `openLut`
(`:329-356`) with that number:

| condition | on 224 bytes | what it would have run |
| --- | --- | --- |
| `length>10000` | false | `error(path)`, without opening the file |
| `length>768` | false | `openBinaryLut(fi, isURL, false)` — the NIH Image header |
| `length==0\|\|768\|\|970` | false | `openBinaryLut(fi, isURL, true)` — the raw 768 |
| `size==0 && length>768` | false | **`openTextLut(fi)`** — `ij.plugin.TextReader` |
| `size==0` | true | `error(path)` |

So the row's measured behaviour is four integer comparisons and an `IJ.error`, and a file
**between 1 and 767 bytes enters no parse arm at all**. `tests/test_lut_loader.py` drives
the whole partition — 0, 100, 224, 767, 768, 970, 1000 and 10001 bytes — and the outcome a
reader would not predict is that **an empty file loads as an all-black LUT with no error**:
`openBinaryLut` returns 256 whatever it managed to read (`:392`), and 0 is in the raw arm's
set.

Two consequences worth separating:

* **The mechanism the ladder's `lut` rung is named for is not what this row needed.**
  `Executer.loadLut` — five spellings against `luts/` — still answers the 36 `.lut` **file**
  rows of `Image ▸ Lookup Tables`, which are in no command table at all
  (`Menus.addLuts` adds a `MenuItem` and nothing else) and still refuse there. This row is
  in `Menus.getCommands()` and is not one of them.
* **`openTextLut` is the module's one named absence and nothing measured reaches it.** It
  needs `ij.plugin.TextReader.open`, a `java.io.StreamTokenizer` walk that is
  `File ▸ Import ▸ Text Image...`'s own row and another ticket's file. Both binary arms are
  transcribed, because a click on a real `.lut` is what the row is for.

**The cell cannot be compared whole and that is the honest reading.** Its two keys are
`wins` and `log`, and PyFiji produces neither (`command_survey.PRODUCED`), so
`cs.observable` raises `Unmeasured` rather than comparing 0 fields out of 2. What is
asserted instead is the term: the recorded `log=` value is derived from
`lut_loader.ERROR_BODY` by applying the harness's own two transforms — `path()`'s directory
collapse (`command_effects.js:652-664`) and `:1599`'s ` \n ` newline escape — and it matches
to the byte, trailing space included.

## 5. The harness's own file, rebuilt by PyFiji's writer

224 is the number the whole of §4 turns on, and reading it off `build/cef/pristine/o.tif`
would be reading it off an untracked artefact. So it is **derived**:
`command_effects.js:1970-1974` records the recipe — `new FileSaver(new ImagePlus("o",
oi)).saveAsTiff(of)` over a `ByteProcessor(8, 8)` filled `x*8+y` — and PyFiji's own
`FileSaver` reproduces the file **byte for byte**: 224 bytes, sha256 prefix `ff14f723` on
both. `test_the_harness_file_is_this_writers_own_tiff` is the rebuild, and the row is then
driven on the same bytes Fiji was given.

That join is worth more than the one number it settles: it says `ij1/tiff_encoder.py` and
`ij1/file_saver.py` agree with the install's writer on a file nobody wrote them against —
an 8x8 single-plane image written by a `command_effects.js` line that exists for a
completely different row's `path=` option.

## 6. A divergence the reference's `outcome` column can see

`ROWS["LUT... "]["outcome_a"]` is **`OK`**, for a row that refused. That is
`IJ.error`'s redirect arm:

    if (redirectErrorMessages) {
        IJ.log(title2 + ": " + msg);
        if (abortMacro && (title.contains("Open")||title.contains("Reader")))
            abortMacro = false;
    } else
        showMessage(title2, msg);

`IJ.java:845-849`. *LUT Reader* contains `Reader`, and `command_effects.js:2333` sets
`IJ.redirectErrorMessages(true)` before every command — so ij1 logged the line and
**cancelled the abort**, and the harness recorded a refusal as `OK`.

That arm is not transcribed (`ij.py`'s `IJ.error` says so, and says it is the one thing the
flag really gates). Without the redirect ij1 shows a modal dialog and aborts, which is what
a **click** gets and what PyFiji does. `test_the_import_row_aborts_where_the_harnesss_arm
_did_not` asserts both sides so the difference is a written-down reading rather than a
surprise for the next ticket that compares an `outcome` column.

## 7. What the composite arms cost, and the overload that was missing

Neither specimen is a composite, so `showLut`'s two composite arms and `invertLut`'s are
graded by the source. They are transcribed rather than named, and one of them needed a
method the tree did not have:

`CompositeImage` has **two** `setChannelLut`s seven lines apart and they disagree about the
display range. `setChannelLut(LUT, int)` (`:663-676`) assigns the table as given;
`setChannelLut(LUT)` (`:643-657`) reads the channel's own `min`/`max` out and **puts them
back over** the new table. PyFiji had the first. `LutLoader` needs the second twice — through
`setChannelColorModel` (`:679-681`) on the palette arms, and directly at `:174` where the
inverted table it installs has no range at all, because `LUT.createInvertedLut` uses the
three-argument constructor.

So `composite_image.set_current_channel_lut` and `lut.Lut.create_inverted_lut` are this
ticket's two other additions, and the pair is only readable together: **two inversions exist
in the tree and they differ by exactly the range.** `image_processor.invert_lut` is
`ImageProcessor.invertLut`, which reads the range before installing and writes it after
(`:242-244`); `Lut.create_inverted_lut` is `LUT.createInvertedLut`, which drops it. The
outcome is the same only because `setChannelLut(LUT)` restores it one frame up.

## 8. The calibration moved in one column and not for the reason it looks like

`docs/wayfinder/mechanism-reach.tsv` had to be re-derived, and the diff is one column:
`sealed`'s `reaches` falls by **13 for every one of the 28 mechanisms** and `ruled_out` rises
by 13. No other reading moves by a row, and the population is the same 422.

**The fourteen new rows are measured not to be the cause.** `port_barrier --method
LutLoader.run` says `refuses`, with 138 refusals behind it — the nearest two being this
class's own `_open_binary_lut` and `_open_text_lut`, then `OpenDialog._open` and `j_open` —
and `--method LutLoader._show_lut` says `refuses` too. `sealed` prunes at **barriers**, and
there is no barrier anywhere on this class's arms to prune at.

What the ticket also added is three methods other rows' paths run through:
`ImageProcessor.setColorModel`, `CompositeImage.setChannelLut(LUT)` and
`LUT.createInvertedLut`, each transcribed with nothing refusing behind it. That is the
candidate, and it is left as a candidate — identifying the 13 rows is a `--witness` per row,
and `tools/mechanism_reach.py`'s standing ruling is that the walk derives a citation and not
a verdict. What the uniformity across all 28 does establish is that whatever moved sits
*above* the mechanisms rather than beside any one of them.

## 9. What #372 left behind

* **`Roi.getGroupColor`'s named absence was rewritten rather than retired.** It said *"PyFiji
  has no `ij.plugin.LutLoader.openLut`"*, and that is now false — `lut_loader.open_lut` is
  the exact call, `noerror:` prefix included. What is left of `:1904-1915` is three lines:
  the static that caches the palette, the *"LUT not found"* log, and `LUT.getRGB`. Left
  unbuilt on #353's rule — `set_default_group` is the only caller and the
  `Roi Defaults...` row above it refuses, so building it would change a number nothing reads
  — and on one further reading: the palette would come out of the install's `luts/` rather
  than out of this repository, so the first test of it would be asserting against somebody's
  Fiji.app.
* **`noerror:` is a total silence for a missing file and a partial one in general.** It gates
  the `IOException` arm (`:352`) and not `error(path)` — which *sounds* partial and is
  complete for the case that matters, because a path that does not exist has length 0, takes
  the raw arm, and fails on the open. `error(path)` is reachable only for a file that is
  there and unparseable. That is what `Roi.getGroupColor`'s *"LUT not found"* handling
  relies on.
* **`Image ▸ Lookup Tables @ invariant` empties at one ADR 0017 tier and not the other.**
  With no install the group held exactly this class's thirteen rows, so `BACKLOG_GROUPS`
  falls 64 → 63; against a real install it would still hold the 36 `.lut` file rows, every
  one of them `NeedsMechanism`. The same ticket landing therefore empties a group or leaves
  it 36 rows deep depending on which tree the count was taken on — no other entry on that
  pin's list turns on which of ADR 0017's two tiers is loaded.
* **`Image ▸ Color ▸ Display LUTs` gets `createImage` for free.** The public static that
  builds a 256x32 sheet from a palette is transcribed and has one caller inside this class;
  that row is `simple_commands`' and refuses on the macro language, and its committed cell
  (`command-effects.tsv:174`) already carries `clip=256x32:8:dc404a61` — the same shape from
  the other side.
