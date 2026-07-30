# DICOM: one row, 978 lines of decoder, and a 5126-entry table

[#55](https://github.com/aseeber/PyFiji/issues/55) — *"DICOM: one row against a 6118-line
class, since the other holds a TIFF"*.

`Cardio (RGB DICOM)` is the whole of `File ▸ Open Samples`' DICOM surface.
[#51](https://github.com/aseeber/PyFiji/issues/51) established that by opening the two
`.dcm.zip` archives instead of reading their names: the other one holds `ct.dcm.tif`, a
big-endian TIFF, and never reaches `ij.plugin.DICOM` at all.

Both rows are built, so `File ▸ Open Samples` goes from **16 rows open and 20 refusing to
18 and 18**. The survey tool's own line counts *rows that run* rather than rows that open an
image, so it read `19 run, 18 refuse` — the extra one is `Cache Sample Images `, which runs
and opens nothing.

> Both figures have moved on: [#57](https://github.com/aseeber/PyFiji/issues/57) built the
> sixteen rows the JDK decodes, so the submenu is **34 open and 2 refusing** and the tool
> reads `35 run, 2 refuse`. Left as written because it is this ticket's own arithmetic;
> `executer`'s two dictionaries are the count, and no document should be read for it.

## 1. The ratio the ticket warned about is 84% data table

#55 called one row against 6118 lines *"the worst evidence-per-line in the whole submenu"*.
Counted rather than quoted:

| `DICOM.java` | lines | what it is |
| --- | --- | --- |
| `:1-978` | 978 | `DICOM` and `DicomDecoder` — the plugin, the tag walk, `getHeaderInfo` |
| `:979-6118` | 5140 | `class DicomDictionary`, whose `dict` array is `:990-6115` |

5140 of 6118 is **84%**, and the 5126 entries themselves are 5126 of those lines. Both numbers
are in the ticket's neighbourhood and they are not the same number, so this table is what the
prose should be read against.

The array holds **5126 entries** of the form `"XXXXXXXX=VRName"`, and `getDictionary()` turns
it into a `Properties` by **position**, not by parsing:

```java
for (int i=0; i<dict.length; i++)
    p.put(dict[i].substring(0,8), dict[i].substring(9));
```

So the asset is those 5126 lines verbatim — [`ij1/dicom_dictionary.txt`](../../src/pyfiji/ij1/dicom_dictionary.txt),
196 KB, checked by `python tools/dicom_dictionary.py --check` — and `dicom.builtin_dictionary`
splits them at 8/9. **It is deliberately not read with `prefs.parse_properties`.** That
parser belongs to ij1's *other* route to the same table: `DICOM_Dictionary.txt` in the ImageJ
directory (`DICOM.java:300-312`), which really does go through `Properties.load` and really
does unescape. Two representations of one table, two parsers, and ij1 has both. The team's
install has no such file, which is what says the built-in table produced the reference —
checked before the digests were trusted, not after.

Two facts about the table that are worth carrying:

- **88 keys hold a literal `x`** — `6000xx00`, `50xx0000`, the repeating groups. `dictionary.get(key)`
  is an exact match on eight hex digits, so they can never be hit. Dead in ij1 too.
- **Three entries are a VR and nothing else**, so their name is the empty string and the line
  reads `": value"`.

## 2. The row's cell, and the two digests that are one string

```
img.w 1000   img.h 1000   img.bd 24   img.n 1   img.dims 1,1,1
img.title Cardio.dcm      img.lut direct       img.dmin 0   img.dmax 254
img.px 2929a1bc           img.prop 1:601e0cf6  img.labels 822aed5a
```

**`img.prop` and `img.labels` are both digests over `getDicomInfo()`'s output.** The first is
the `Info` property (`DICOM.java:161`); the second is `getStack().getSliceLabel(1)`, and for a
one-slice stack with an `Info` and no `Slice_Label` prop that is `getTitle()+"\n"+info` —
`ImagePlus.java:1779`, whose own comment reads `// DICOM metadata`. They share no arithmetic
beyond the string, so agreeing with both is much stronger than agreeing with either.

Stronger still: [`cardio-info.txt`](cardio-info.txt) is Fiji's own dump of that string, 4616
characters and 101 lines, and PyFiji's is **byte-identical**. A digest can only say *wrong
somewhere*; the text says where.

### Two rules nobody would write down from intent

**`tag2hex` returns eleven characters and the eleventh is a NUL.** `:929-943` allocates
`char[11]`, sets index 4 to `,` and index 9 to a space, and fills 8 down to 0 skipping 4 — so
index 10 is never assigned. `getDicomInfo` then maps every character below `' '` except `\n`
to a space (`:762-763`), so every line arrives as `gggg,eeee` plus **two** spaces. Read off
`ct.dcm.tif`'s saved `Info` header before this module existed, and confirmed against Fiji's
own dump.

**A `Sequence:` line is not marked as nested while its contents are.** `addInfo` prefixes `>`
under `inSequence && vr!=SQ` (`:770`), and the `vr` it tests is the one `getHeaderInfo` may
have just rewritten from the dictionary (`:806-807`) — a field mutated inside the call above
it. Seventeen lines of Cardio's dump take the prefix and four `Sequence:` lines do not.

## 3. What `img.dmax=254` settles, and what it cannot

#55 asked for this before anything was written: the cell says `0..254` where
[ADR 0012](../adr/0012-reader-packages.md) established RGB's display range is a fixed
`0..255`. **The ADR is right about the fallback and wrong about "fixed".**

`ColorProcessor.java:18` is `protected int min=0, max=255` with no `findMinAndMax` behind it,
so nothing in the *reader* moves it — which is all the ADR could measure, because nothing
could open an RGB file with a window and a level. `ColorProcessor.setMinAndMax` (`:161-186`)
exists, and `DICOM.run` calls it from the Window Center and Window Width tags (`:144-154`).

Two things separate that processor from the other three:

| processor | stores | pixels |
| --- | --- | --- |
| `ByteProcessor` (`:436-437`) | `(int)Math.round(...)` | untouched — the 256 LUT entries are remapped |
| `ShortProcessor` (`:272-273`) | `(int)Math.round(...)` | untouched — rescaled into a display buffer |
| `ColorProcessor` (`:168-169`) | **`(int)`** — truncates | **rewritten in place** through a 256-entry table |

**`254` is the truncation's own witness.** The window tags give `-0.5` and `254.5`;
`Math.round` would have stored `0` and `255` and been indistinguishable from the fallback.

**And `img.px` cannot witness the window at all.** The table is
`v = (int)(256.0*(i - (int)min)/(max - min))` with the *doubles* in the divisor — here
`(int)(256.0*i/255.0)` — which is `i` for every `i` in `0..254` and clamps `255` back to
`255`. **The identity.** So the pixel digest agrees with a plain planar de-interleave and says
nothing about whether the step ran. Saying that out loud is the point: a pixel digest that
agrees for the wrong reason is worse than one that disagrees.

## 4. A one-slice stack's label is derived, and which door decides it

This took a Fiji launch, because no reading of the source settled it.
[`dicom-reference.tsv`](dicom-reference.tsv) is the measurement, with the same two rows
opened **two ways** in one run:

| row | door | `Slice_Label` prop | `getSliceLabel(1)` |
| --- | --- | --- | --- |
| `CT (16-bit DICOM)` | `new Opener().openImage(path)` | 4977 chars | `ct.dcm\n…` — the prop |
| `CT (16-bit DICOM)` | the menu row | **null** | `ct.dcm.tif\n…` — derived |
| `Cardio (RGB DICOM)` | `new Opener().openImage(path)` | null | `Cardio.dcm\n…` — derived |
| `Cardio (RGB DICOM)` | the menu row | null | `Cardio.dcm\n…` — derived |

Four characters and two mechanisms. `ImagePlus.getStack()`'s `if (stack==null)` branch
(`:1771-1786`) is a three-way rule — a `Slice_Label` prop wins, then an `Info` property makes
the label `title + "\n" + info`, then nothing — and `File ▸ Open Samples` always reaches the
second arm because **`ImagePlus(String)`'s copy list drops the prop**:

```java
properties = imp.getProperties();      // ImagePlus.java:149 — the Info map
```

`imageProperties`, where `setProp` writes and where `Slice_Label` lives (`:1525-1537`), is not
on that list. The same copy is why `img.class` for both rows is `ij.ImagePlus` and not
`ij.plugin.DICOM`, and it is the same mechanism [#52](https://github.com/aseeber/PyFiji/issues/52)
found for `composite` and `openAsHyperStack`.

**Three PyFiji defects fell out of this**, all in code older than the ticket:

1. **`apply_slice_labels` applied `openStack`'s rule to every file.** `FileOpener.open` opens
   `if (fi.nImages>1) return openStack(cm, show);` (`:72-73`) — an early return — so
   `openStack`'s `:285-288` and `open`'s own `:162-163` are **mutually exclusive**. A single
   image gets the prop, never stack labels.
2. **`from_path_or_url` carried `slice_label_prop`.** Not on the copy list.
3. **`command_survey.labels_digest` read `imp.slice_labels` directly**, so every
   single-image row with an `Info` hashed as `null`. Three rows in #43's reference have one.

## 5. `CT (16-bit DICOM)`'s last two keys, and one prediction that was wrong

The row was at 21 of 23. Both were reader work, and #55 called one of them correctly:

- **`img.cal`'s seventh field**, `getFunction()`. The file carries `cf=0`, `c0=-32768.0`,
  `c1=1.0`, `vunit=Gray Value` — `Calibration.setSigned16BitCalibration()`'s own coefficients,
  applied by ImageJ 1.48j because the DICOM header says `Pixel Representation: 1` and saved
  into the TIFF. **Not** its Rescale Intercept and Slope, which are -1024 and 1 — a reader
  that took those would produce a plausible wrong answer. `FileOpener.setCalibration:415-427`
  is the block, and its three guards each needed a synthetic test: no `vunit` means no block,
  fewer than two coefficients discards them (and the loop **breaks** on the first gap), and
  the function must be in `0..13` or be `UNCALIBRATED_OD` (21), which is a separate `||` arm
  because it is outside the range and needs no coefficients.
- **`img.labels`**, and here the ticket's prediction was wrong. It said *"the metadata's
  `Labels` is `["ct.dcm"]`, a slice label on a single-image TIFF; PyFiji leaves it unset"* —
  and applying it would have been wrong twice over, per §4. The label Fiji records is derived
  and its first line is `ct.dcm.tif`, where the file's stored label says `ct.dcm`.

## 6. What is refused, by name

Every arm below is one the row does not reach, so none of it is evidenced. Refusing is
[ADR 0012](../adr/0012-reader-packages.md)'s own rule: a transcription with no specimen is a
guess wearing a citation.

| refused | ij1 lines | why there is no specimen |
| --- | --- | --- |
| compressed transfer syntaxes | `:592-596` | **ij1's own refusal**, reproduced — `CompressedDicom` |
| big-endian transfer syntax | `:598-599`, `:494-497` | flips `littleEndian` mid-walk on the first `0x0800` group word |
| the ACR/NEMA fallback | `:561-570` | needs an endianness nothing declares; `Cardio.dcm` has `DICM` at 128 |
| 8- and 16-bit greyscale | `:129-134`, `:195-216` | `convertToUnsigned`, the signed-16-bit calibration, a `ShortProcessor` window/level |
| 32-bit and float pixels | `:643-644`, `:694-696` | `BITS_ALLOCATED==32` and the `FLOAT_PIXEL_DATA` tag |
| palette DICOMs | `:719-727` | three LUT tags turn `GRAY8` into `COLOR8` |
| interleaved RGB | `:732-736` | the other half of a two-line fork |
| multi-frame studies | `:605-611`, `:124-128` | `openStack` and a mid-stack `setDisplayRange` |
| `rescaleSlope != 1.0` | `:113-130` | the open-as-float branch: `IJ.run("32-bit")`, then Multiply and Add |
| `getInfo` / the `OpenDialog` arm | `:82-84`, `:187-192` | `Image ▸ Show Info...`'s door, and the file chooser |

The greyscale refusal is the widest one and worth naming plainly: **PyFiji refuses every
greyscale DICOM**, which is most of what a real DICOM reader is for. That is a deliberate
consequence of having exactly one specimen, and the row that would change it is not in
`File ▸ Open Samples`.

## 7. Two divergences declared

**The string charset is the platform's.** `getString` is `new String(byte[])` (`:320-331`),
which uses `file.encoding` — windows-1252 on this desktop — so `dicom.PLATFORM_CHARSET` is
`locale.getpreferredencoding(False)`. Cardio's own string values use only bytes ≥ 0xA0, where
cp1252 and latin-1 agree, so **the choice is unevidenced on the one specimen** and is made the
faithful way rather than the convenient one.

**`Float.toString` and `Double.toString`'s E-notation forms are refused rather than
approximated.** `ct.dcm.tif`'s saved header shows ij1 producing `1.4E-45` and `4.1494753E-34`
through the `FL` arm (`:823`), so the arm is live on real files; matching Java's
shortest-round-trip float text is a separate problem and no committed reference needs it from
PyFiji. Cardio has no `FL` or `FD` tag.

## 8. Where the numbers came from

- **1570 tests pass** (1558 before the mutation sweep's and the review's own gaps were closed).
  `tests/test_dicom.py` has six sections: the whole cell both ways, the ADR contradiction, the
  dictionary, the tag walk and its two digests, the rules Cardio cannot exercise, and the
  refusals.
- **43 mutants over the new arithmetic, every one killed**, with one deliberate no-op control
  surviving. Thirteen of the first pass survived and every one was a real gap — the arms
  Cardio's own values happen to agree with. One mutant is **undistinguishable** and is
  recorded as such rather than covered by a test that would pass either way:
  `getSpatialScale`'s `i > 0` versus `i != -1` differ only at `i == 0`, which forces
  `yscale = 0.0`, which the next guard rejects.
- `tools/command_survey.py --check`, `samples_survey.py --check`, `jdk_decoders.py --check`
  and `dicom_dictionary.py --check` all exit 0.
- **One Fiji launch, twice** (the second to add the menu-door rows). `~/.imagej/IJ_Prefs.txt`
  byte-identical both times, via `Runtime.getRuntime().halt(0)`.

**One intermittent failure was observed and it is not this ticket's.**
`test_command_marshal.py::test_a_real_conversion_through_the_menu_redraws_the_window_it_belongs_to`
failed once in seven full-suite runs and passed 25 times in a row on its own. It drives a real
worker thread and a Qt event drain over a **GRAY16** stack, so it reaches none of the paths
here — the `TRUNCATED_RANGE_TYPES` arm is `COLOR_RGB` only, and nothing in it reads
`slice_label` or `color_processor`. Recorded rather than rounded away: a suite that passes six
times out of seven is not a suite that passes, and the next session should not have to
rediscover which test it was.
