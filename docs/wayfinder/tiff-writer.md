# PyFiji writes a file, and jjs turned out not to be preference-free

Findings from [#89](https://github.com/aseeber/PyFiji/issues/89),
`File ▸ Save As ▸ Tiff...` — `ij.plugin.filter.Writer` at the argument `tiff`, and the
twelve `FileSaver.saveAsTiff(path)` call sites
[#78](https://github.com/aseeber/PyFiji/issues/78) counted in smFRETanalyzer.

**Every byte of all 80 files agrees with ij1 1.54p.** The reference is
`docs/wayfinder/tiff-writer-reference.tsv`: 37 specimens × two byte orders, plus four
dispatch rows and two gap rows, each carrying **the whole file** as hex.
`tools/tiff_writer_survey.py --compare` replays them at 2342 cells.

| | before | after |
| --- | --- | --- |
| files PyFiji can write | **0** | any TIFF ij1 can |
| reference rows | — | **80**, whole files |
| cells agreeing with ij1 | — | **all 2342** |
| `FileInfo` fields | 8 (reader's) | **40**, both ends |
| preferences that decide a file's bytes | 0 | **1** |
| rows a click **runs** | 52 | 52 |
| rows refusing by name (`NotBuilt`) | 372 | **371** |

## 1. The row is not what got built, and that was the ticket's own reading

`Writer` is a `PlugInFilter`, so a click cannot reach `run(ImageProcessor)` without
`PlugInFilterRunner` — the same wall
[#85](https://github.com/aseeber/PyFiji/issues/85)'s `Find Maxima...` stopped at, and
[ADR 0014](../adr/0014-evidence-tiers.md)'s largest unbuilt mechanism at 105 rows.
So `File ▸ Save As ▸ Tiff...` was `executer.MECHANISM_GAPS`' **second** entry and the first
whose gap was **two mechanisms deep**: behind the runner, the no-argument `saveAsTiff()`
needed `ij.io.SaveDialog`, `OpenDialog`'s sibling and
[#61](https://github.com/aseeber/PyFiji/issues/61)'s shape exactly.
[#482](https://github.com/aseeber/PyFiji/issues/482) built the second of the two and the row
runs; `docs/wayfinder/save-dialog.md` is where it went and what the other seventeen labels on
that name did.

The ticket said so in advance — *"the port needs the path arm without the dialog. Building
the row gives the port what it needs plus a dialog it must bypass"* — and what is built is
the part the twelve call sites use, whole.

**The mechanism bucket had no assertion of its own until now.** It was covered only by the
partition's sum, which is the asymmetric-check hazard `measuring.md` describes: a bucket
with no number can absorb a row from either neighbour in silence.
`tests/test_menus.py` now pins it at `len(MECHANISM_GAPS)`, and the `NotBuilt` line reads
`365 + ROI_POPUP_LEAVES - 2` — two subtractions with **two destinations**, which the sum
cannot tell apart.

## 2. `jjs` is not preference-free, and the preference it loads decides every byte

[`measuring.md`](../agents/measuring.md) §3 says a `jjs` run cannot reach `IJ_Prefs.txt`:
*"`IJ_Prefs.txt` is not backed up, it is unreachable — no JVM here can write it."* That is
true of `ij.process` and `ij.plugin.filter`, and **false of `ij.io.Opener`**. Its static
initialiser calls `Menus.getCommands()` (`Opener.java:48-51`), which at
`Menus.java:1343-1344` calls `IJ.init()` whenever `pluginsTable==null` and the JVM is not
headless — and `IJ.init()` is `Prefs.load(m, null)` (`IJ.java:424`). So merely resolving
`Java.type("ij.io.Opener")` **reads this machine's preferences file**. Measured by
bisection over six class names, one at a time.

It is a read and not a write — `Prefs.savePreferences` still has its two unreachable call
sites — so no reference in this repo was corrupted. What it moved is worse than a
diagnostic:

```
Prefs.intelByteOrder   field initialiser (Prefs.java:94)   true    -> little-endian
                       loadOptions, bit 13 (:568)          false   -> BIG-endian
```

Bit 13 is **not** in ij1's own `defaultOptions` (`:552-553`) and is **clear** in the team's
`prefs.options`. So **a running Fiji writes big-endian TIFFs**, a fresh one does too, and
only a JVM that never loaded the preferences writes little-endian. A generator that saved
before it opened would have measured one of those; one that opened first, the other;
neither would have said which.

`docs/wayfinder/tiff-writer-env.tsv` records both values from one JVM — `intel.fieldInit`
read before any such class is resolved, `intel.afterOpenerLoad` read after `Opener` is
resolved on purpose at the end — and every sweep row sets the field explicitly and says
what it set. `prefs.INTEL_BYTE_ORDER_BIT` is the registry entry, and it is **the first key
here whose value decides the bytes of a file**: `div-by-zero` (#86) changes a pixel's
value, this changes the layout of every value.

It is also the **second** bit whose declared default and loaded default disagree, after
`AUTO_RUN_EXAMPLES` — and the first where the disagreement is observable in a file.

## 3. The whole file is a column, and that is the reusable part

`TiffEncoder` is 556 lines of arithmetic about offsets. An off-by-one in `imageOffset`
produces a file every *field* of which is individually plausible, so a reference listing
fields cannot catch it. Recording the entire file as hex can, and it only works because
the specimens are chosen to reach an arm rather than to look like an image: 7×5 pixels, the
largest file 4765 bytes.

Two things had to be true for that to be evidence rather than a tautology.

**The specimens are a recipe in two languages, joined by `in_md5`.** A writer reference
cannot start from a file PyFiji reads, because the metadata under test — LUT, calibration,
slice labels, composite channel LUTs — is exactly what a read-and-rewrite would launder.
So `tools/tiff_writer_reference.js` builds each specimen in ij1's own classes from
arithmetic and `tools/tiff_writer_survey.py` builds it again in numpy, and every row
carries a digest of the input pixels. Three drifts were caught by that column before any
writer column failed.

**The reference's own shape is asserted**: 80 rows, three groups, both byte orders per
specimen per door, and the set of columns `--compare` reads equal to the set the generator
writes minus the prose. #86 and #104 both found instruments that could not fail by asking
fewer questions; here, losing `hex` would leave a test that says nothing.

### Two specimen bugs the reference found in its own generator

**`imp.getStack()` is not a read.** The pixel-digest helper called it unconditionally, and
for a single-image `ImagePlus` that *creates* the stack, caches it, and derives slice 1's
label from `getTitle()+"\n"+Info` (`ImagePlus.java:1769-1786`) — after which
`hasImageStack()` is true and `FileSaver.java:104-108` copies that label into the file. So
the `singlemeta` row came back 369 bytes with a `labl` block a save of that image does not
produce. **The instrument had changed the subject.** The fix was to dispatch the digest the
way `getFileInfo` does, and the arm the mistake found is now measured on purpose by
`derivedlbl` — which matters, because smFRETanalyzer calls `getStack()` constantly and so
runs in the materialised state.

**`0.0/0.0` is the CPU's NaN, not a specification.** The float specimen's NaN came back
`0xffc00000` — x86's default NaN with the **sign bit set**, which Java permits and numpy
does not produce. A reference row whose value depends on the CPU is fragile, and a re-run
elsewhere would differ silently. The generator now writes
`Float.intBitsToFloat(0x7fc0dead)`, which is quiet with a payload — and the payload
surviving is the claim the row exists to make, `Float.floatToRawIntBits` being what
`ImageWriter.java:166` uses.

## 4. Six things a source read gets wrong

- **`ImagePlus.getFileInfo`'s LUT test is two questions joined by `or`, and neither
  implies the other.** `!lut.isGrayscale() || !ip.isDefaultLut()`: a colour palette fails
  the first, and the **inverting ramp** passes the first and fails the second, because
  white-to-black is grey at every entry and is not the identity. Both make an 8-bit image
  `COLOR8`; only the second also sets `whiteIsZero`, which is the one thing that moves
  PhotometricInterpretation off 1. `g8lut` and `g8inv` are the same file size and differ in
  that byte.
- **The 8-bit arm calls `addLut` unconditionally and the 16- and 32-bit arms do not.** So a
  plain 8-bit file reports `lutSize=256` with **no** ColorMap tag, while a plain 16-bit one
  reports 0. A shared helper would have flattened that and added 1536 bytes to every
  16-bit file.
- **`FileInfo.getType()` is broken for 16-bit unsigned.** `FileInfo.java:249` is
  `case GRAY10_UNSIGNED: case GRAY12_UNSIGNED: GRAY16_UNSIGNED: return "ushort";` —
  three labels and only two are `case` labels. `GRAY16_UNSIGNED:` is a Java *labelled
  statement*, so the commonest 16-bit file there is falls to `default` and `toString`
  prints an empty type. Measured: every `g16*` row's `fi_str` reads `type=` where the
  8-bit rows read `type=byte`. It is the whole of what a user sees when a stack exceeds
  4 GB (`TiffEncoder.java:146`).
- **The colour map puts each 8-bit value in the *high* byte of a 16-bit word.** TIFF's
  ColorMap is 16-bit and a reader is meant to scale by 257; ij1 shifts by 8 (`j =
  littleEndian?1:0`, `:358`), so an ij1 colour map maxes at `0xFF00`. Not a bug the writer
  can fix — `TiffDecoder` reads its own files back the same way — but it is why the block
  is transcribed as a byte layout and not as `value * 257`.
- **`writeScale`'s overflow clamp shares one denominator between both axes.** At a 0.1 nm
  pixel `1/pixelWidth * 1e6` wants 1e13, so the denominator becomes
  `(int)(Integer.MAX_VALUE / max(xscale, yscale))` — computed from the **larger** scale,
  so the coarser axis loses precision. `bigscale` is the only row that reaches it.
- **`Calibration.setUnit` rewrites its argument.** `sanitizeUnit` maps `"um"` to `"µm"`,
  `"A"` to `'Å'` and empty to `"pixel"` — and PyFiji's `Calibration` had public fields
  with no setter, so assigning `cal.y_unit = "um"` bypassed it and wrote a file **five
  bytes shorter** than ij1's. Found by the comparison, on `origins`.

## 5. `writeChars` is UTF-16 and the description is not

Two string encodings in one file and they are not the same.

The **description** (tag 270) goes through `appendEscapedLine`, which turns everything
outside `0x20..0x7e`, plus the backslash, into `\uXXXX` with **uppercase** hex
(`Tools.hexDigits`) — because `TiffDecoder` reads it back with `java.util.Properties`,
whose format has its own escapes. So the description is pure ASCII by construction, which
is the only reason `String.getBytes()`' platform charset at
`TiffEncoder.java:481` is safe: on this machine that is windows-1252, and a caller who set
`fi.description` directly would bake this desktop's encoding into the file. That is
`measuring.md`'s `FileWriter` hazard in a place nobody would look for it.

The **metadata** block (tag 50839) goes through `writeChars`, which writes `s.charAt(i)` as
two bytes — UTF-16 in the encoder's byte order, no escaping. So `stack8lbl`'s `thirdµ`
label survives as a `µ` where the same character in `unit=` becomes `µ`. PyFiji
refuses a character above the BMP there rather than mis-sizing the block: Java counts code
**units** and `getMetaDataSize` sizes with `length()*2`, so an astral character is two to
Java and one to Python and every later offset would move.

## 6. The property order in the file is a Java `Hashtable`'s

`getPropertiesAsArray` (`ImagePlus.java:1580-1592`) flattens a `Properties` object in its
own enumeration order, and that order **reaches the bytes**: `stack8lbl` sets `alpha` then
`beta` and ij1 writes `beta|two|alpha|one`. "Unspecified" is not a licence to use insertion
order, so `file_saver._hashtable_order` reproduces it — bucket `(hash & 0x7FFFFFFF) %
capacity`, buckets walked from the **top of the table downward**, newest first within a
bucket, capacity 11 growing at nine entries. `String.hashCode` is specified rather than
merely implemented, which is what makes it reproducible at all.

**This is the second store PyFiji had to grow to write a file.** `ImagePlus` had `info`
standing in for one property and `slice_label_prop` for another; ij1 has **two** maps —
`properties` (which `setProperty` writes and `Info` lives in) and `imageProperties` (which
`setProp` writes and this method flattens) — and they are not interchangeable. `props` is
now the second one, with `slice_label_prop` a view of its `Slice_Label` entry rather than a
field beside it.

## 7. Three residues, each with its mechanism named

**ADR 0007's collapsed display range is observable here, for the first time.**
`getDescriptionString`'s `min=`/`max=` come from `ip.getMin()`/`ip.getMax()` — the
**processor's** range — not from `imp.getDisplayRangeMin()`. ADR 0007 folded ij1's three
copies into one `Lut` on the grounds that they serve one semantic, and they do for every
non-composite image. They do not for a `CompositeImage` whose channel ranges arrived from a
file: those land on `lut[]` and never on the processor, whose 8-bit `int min=0, max=255`
never moved, so ij1 writes no `min=` line and PyFiji would write the channel's.
`hyperluts`' channel 1 range is 0..255 so the reference stays exact either way, and
reversing the collapse is a decision rather than a transcription — a ticket of its own.

**`setChannelLut` plus `setPosition` installs the channel's LUT on the processor in
COMPOSITE mode**, which `composite_image.py`'s header implies cannot happen: it argues
from `updateImage`'s `if (mode!=COMPOSITE)` at `:226` that two of the three modes leave the
reader's palette alone. Measured otherwise — after `setChannelLut(lut, c)` and
`setPosition(c,1,1)` on a window-less composite, `getProcessor().getColorModel()` is no
longer grey. The mechanism is somewhere in `setup`/`updateImage`'s `cip[]` graph and is not
identified. The two composite specimens avoid it by getting their palettes the two ways a
*reader* does — `hyper` from the stack's colour model, `hyperluts` from
`getOriginalFileInfo().channelLuts` — which is the door #52 measured, and both agree
exactly. #52's own reference row is untouched and still passes.

**`Double.toString`'s digits can disagree with Python's, and one case is measured.**
Both aim for the shortest decimal that round-trips and Java 8's `FloatingDecimal` does not
always achieve it (JDK-4511638, fixed in JDK 19).
`Double.toString(Double.MIN_VALUE)` is **`4.9E-324`** in this JVM where `repr` gives
`5e-324`. So `image_plus.java_double_string` is exact over every value in evidence — two
E-notation cells measured against ij1 plus every decimal-range number in the other 74 rows
— and known-wrong at the bottom of the subnormal range. Reaching it needs a 32-bit image
whose display range is a subnormal. `dicom._java_number` keeps its refusal for
`Float.toString`, where the gap is not exotic: `Float.toString(Float.MIN_VALUE)` is
`1.4E-45` against a shortest-float32 `1e-45`, and `ct.dcm.tif` really carries that string.

## 8. What refuses, and the one that would have lost data quietly

Every refusal names one class.

| door | class | why not now |
| --- | --- | --- |
| `saveAsTiff()`, no path | `ij.io.SaveDialog` | the chooser, forking on `Prefs.useJFileChooser` exactly as `OpenDialog` does — #61's shape. The **dispatch** it feeds is built |
| `fi.roi`, `fi.overlay` | `ij.io.RoiEncoder` | #60 built the *decoder*. A TIFF that silently lost its selection is the failure a writer must not have, so the write is refused |
| a virtual stack | four `write*VirtualStack` arms **and** `FileSaver.java:193-196` | the dangerous half is the second: the refusal to save a virtual stack **in place**. Pixel arms without that guard could overwrite the file being read |
| `ImageWriter`'s `default:` | — | ij1 falls through and writes **no pixels**, leaving a header whose StripByteCount promises data that is not there. PyFiji raises: a silent short file is the one outcome not worth reproducing |
| ten other formats | `GifWriter`, `JpegWriter`, `BMP_Writer`, `PNG_Writer`, `PNM_Writer`, `FITS_Writer`, `ZipOutputStream`, `ImageWriter` raw, `TextEncoder` | `Writer`'s eleven arms are all transcribed; ten reach a `FileSaver` method that raises by name |
| `FileSaver.save()` | `GenericDialog` + `SaveDialog` | `File ▸ Save`'s own resave-in-place logic, two dialogs deep |
| `setupFFTSave` | `ij.process.FHT` | reachable only with an FHT property **and** a path containing `FFT of ` |

The `withroi` gap rows are not skipped: they record the 128 bytes ij1 writes for a
rectangle, so the gap has a size and a metadata layout the day somebody closes it, and
`tests/test_file_saver.py` asserts the *pairing* — ij1 wrote bytes, PyFiji refused by name.

## 9. The mutation pass, and what it found in itself first

**30 mutants, 29 killed, 1 survivor** (`build/mutate89.py`, gitignored). Every arithmetic
mutant over `TiffEncoder`'s offsets died in a second against the `hex` column, which is
what a whole-file reference is for. The interesting results were elsewhere.

**Two real gaps, both now tests.** `appendEscapedLine`'s boundary is `c<0x7f` and no
specimen carries a DEL, so `<` and `<=` agreed across all 80 rows; and
`LookUpTable.isGrayscale`'s `mapSize < 256` floor was inert because every specimen has a
256-entry palette — while the repository holds `centipede-mivart.png`, a **two-entry**
indexed PNG (#57), for which the floor is what makes such an image COLOR8.

**One survivor, inert by construction.** `writeRGBImage`'s `count = fi.width*24` is eight
rows per chunk, and the chunk size cannot change a byte — only how often
`IJ.showProgress` fires, which no specimen is large enough to turn on.
`test_the_rgb_chunk_size_is_the_one_mutation_survivor_and_it_is_inert_by_construction`
drives the same image at three chunk sizes and asserts one file, which is what says
"inert" rather than "unexamined".

**And the first run of the harness was itself the finding.** Nine of thirty mutants never
ran — six because the replacement string was a *substring* of the original, which the
harness reported as *"already present"*, and three because the search string never matched
(one of them named the wrong file). A pass that reports 21 of 30 as `18 killed, 3 survived`
looks like a result. So the harness now distinguishes **MALFORMED** from **AMBIGUOUS**,
and the count in the summary is the count of mutants *attempted*.

**The tenth was worse.** Removing `getCount`'s `imageSize<4` arm does not make the code
wrong, it makes it **loop forever** — `(1//4)*4` is 0 and the chunk generator never
advances. It hung the first run, and killing that run skipped the `finally` that restores
the file, so the mutant was left live in the working tree. #86 learned this exact lesson
and the harness had not carried it over. There is now a per-mutant `TIMEOUT` (a hang is a
kill, and a *bounded* one) and a `--verify` mode that finds a live mutant mechanically: a
target containing a mutant's replacement **without** its original is a file the harness
left edited.

## 10. What this does not say

The reference is **one build of ij1** (`1.54p`) on one JVM, and two of its findings are
properties of that JVM rather than of the file format: the `Double.toString` digits above,
and the fact that a jjs run loads the preferences at all — which depends on
`GraphicsEnvironment.isHeadless()` being false, so a genuinely headless run would take
`Menus.getCommands()`' other branch and keep `intelByteOrder = true`. Both are recorded in
`tiff-writer-env.tsv` rather than in prose, because prose travels away from the numbers it
is about.

And nothing here is measured against a **running Fiji**. It does not have to be —
`FileSaver.saveAsTiff(path)`'s transitive calls reach `Prefs` (the byte order, now swept
both ways), `IJ.showStatus`/`showProgress` (inert with no instance) and nothing else, which
is `measuring.md` §3's own mechanical test. The one thing a launch would add is the
`SaveDialog` that is refused.
