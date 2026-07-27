# The slice's own files, and what reads them exactly

Asset for [Verify the slice's own files open under the surveyed pure-Python readers](https://github.com/aseeber/PyFiji/issues/28).

[`pure-python-readers.md`](pure-python-readers.md) mapped coverage against files
**Bio-Formats itself wrote**, and said so: *"Nothing about the team's actual
files."* This is the team's actual files.

Regenerate every number here with two commands. The first needs Fiji once; the
second never does:

```bash
"C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple --run tools/slice_reference.js
```

```bash
python tools/slice_survey.py --all-pgm
```

Versions pinned throughout: **Fiji 2.14.0 / ij1 1.54p**, the tree at
`C:\Utility\Fiji.app`; tifffile 2025.5.10, Pillow 12.3.0, numpy 2.2.6 in the
repo's `.venv`. Fiji's read is committed as
[`slice-reference.tsv`](slice-reference.tsv) (71 rows, one per file, with an MD5
per plane), its rough edges as [`slice-quirks.tsv`](slice-quirks.tsv), and its
`Show Info` output as [`slice-showinfo.txt`](slice-showinfo.txt) — those three are
the part that has to survive on a machine with no Fiji, and
`tests/test_slice_readers.py` diffs against them.

## 1. The answer first

**The surveyed reader set is sufficient, and the slice needs no new dependency at
all.** Every one of the 69 image files is opened by **layer 1** — ij1's own
`Opener`, no `HandleExtraFileTypes` plugin and no Bio-Formats — and every plane
comes back byte-identical to Fiji's:

| | files | reader | verdict |
| --- | --- | --- | --- |
| PGM | 68 | **twenty lines of numpy** | 68/68 planes byte-identical, `uint16` |
| PGM | 68 | Pillow | 68/68 byte-identical **after a cast**; mode `I` is int32 |
| TIFF | 1 | tifffile, per page | 2/2 byte-identical, order exact |
| TIFF | 1 | Pillow | 2/2 byte-identical, mode `I;16` |
| TIFF | 1 | **`tifffile.imread()`** | **1 of 2 planes, silently** — §4 |

So no format needs a reader written, no conversion step, and no scope cut. What
*is* now a live decision is the opposite one — whether to take `tifffile` at all,
given that PGM needs nothing. That is
[Decide which reader packages PyFiji ships, and which formats it reads itself](https://github.com/aseeber/PyFiji/issues/31),
and §7 is the evidence it starts from.

> **Corrected 2026-07-27 by [#31](https://github.com/aseeber/PyFiji/issues/31).** This
> section said *"Pillow is already a baseline dependency"* and §8 priced it at 0 MB.
> **It was not one:** `pyproject.toml` shipped PySide6-Essentials and numpy, and Pillow
> was a `tools` extra imported nowhere in `src/`. Its real marginal cost is **15.1 MB**
> against `tifffile`'s **1.5 MB**, which reverses the weighing this passage was
> setting up. The error and its mirror image — §5's note that `imageio` is *not*
> installed here though #5 names it — are one error, now `CONTEXT.md`'s fourteenth
> caution. `tifffile` ships; Pillow does not ([ADR 0012](../adr/0012-reader-packages.md)).

## 2. What is actually in the folder

71 files, 1.6 GB, all measured by reading their headers rather than their names:

| | n | bytes each | what it is | ij1 `getFileType` |
| --- | --- | --- | --- | --- |
| `z*_{green,red}_cam{0,1}.pgm` | 68 | 24,624,667 | `P5`, **4302×2862**, `maxval=65535`, 19-byte header, big-endian raster | `PGM` = 4 |
| `z35250_green_cam0_l12decon.tif` | 1 | 16,777,728 | `II*\0`, **2048×2048 uint16 × 2 IFDs**, uncompressed, `photometric=1` | `TIFF` = 1 |
| `run_args.json` | 1 | 1,973 | the acquisition tool's argv and resolved parameters | `TEXT` = 12 |
| `zstack_index.csv` | 1 | 5,731 | a per-file index: `mean`, `max`, focus score | `TABLE` = 18 |

17 z positions × 4 channel/camera combinations = 68, matching `run_args.json`'s
own `n_snaps_total`. Neither non-image opens as an image: `Opener.openImage`
returns `null` for both, which is correct — `Opener.open` would put the JSON in an
editor window and the CSV in a Results table.

**Which layer, per file.** `FileInfo.fileFormat` records it: the TIFF is `2`
(`FileInfo.TIFF`, ij1's own `TiffDecoder` + `FileOpener`) and every PGM is `8`
(`FileInfo.PGM`, reached by `IJ.runPlugIn("ij.plugin.PGM_Reader", path)` at
`Opener.java:344-345` — still ij1's own jar). Nothing in the slice reaches Fiji's
29 `HandleExtraFileTypes` delegates or Bio-Formats' 177 readers, so the map's hard
constraint is not in play for this data.

## 3. What Fiji itself makes of them

The reference columns worth reading, because three of them are load-bearing for
milestone 1 and one of them is empty:

| | TIFF | PGM |
| --- | --- | --- |
| dimensions | 2048×2048, **stackSize 2**, nZ=2 | 4302×2862, stackSize 1 |
| bit depth | 16 | 16 |
| display range on open | **0..10870** | the file's own, e.g. 245..2965 |
| inverted LUT | no | no |
| pixel size / unit | 1/1/1, unit **`" "`** | 1/1/1, unit `"pixel"` |
| calibration function | `NONE` (20) | `NONE` (20) |
| slice labels | two, both empty | none |

- **No file in the slice carries spatial calibration.** Both are 1 pixel per
  pixel with `Calibration.NONE`, so "the reader recovers the calibration" would be
  saying nothing here. A survey column that is vacuous is worth naming as vacuous
  rather than scoring as a pass.
- **The display range on open is the current plane's true min..max**, not an
  autoscale: `FileOpener.java:133` calls `resetMinAndMax()`. The TIFF's `0..10870`
  is plane **1's** extent; plane 2's is `0..992`, and the stack still opens with
  one range covering both — which is exactly the broadcast behaviour
  [ADR 0007](../adr/0007-image-data-model.md) reproduces, now confirmed against
  the team's own file rather than against a synthetic one.
- **The TIFF's calibration unit is a single space.** `TiffDecoder.java:480-481`:
  `ResolutionUnit == 1` (NONE) sets `fi.unit = " "` rather than leaving ij1's
  default `"pixel"`. Two files, two different units, neither calibrated.
- **`getOriginalFileInfo()` on a PGM is a stub**: `width=0, height=0, type=byte`
  for a 4302×2862 16-bit image, because `PGM_Reader.java:91-95` builds a bare
  `FileInfo` with only the format, directory and name set. Anything reading
  dimensions back out of `FileInfo` gets zeros.

## 4. The one silent shortfall, on the file milestone 1 names

**`tifffile.imread()` returns one plane of two and looks complete.**

```
tifffile.imread(fixture).shape     -> (2048, 2048)      # plane 1 only
TiffFile(fixture).pages            -> 2
TiffFile(fixture).series           -> 2
```

The two planes are **different images** — plane 1 has max 10870 and mean 3.03,
plane 2 max 992 and mean 39.55 — so this is not a thumbnail or a duplicate being
dropped. The reason is visible in the file: each page carries its own
`ImageDescription` of `{"shape": [2048, 2048]}`, written by `tifffile.py` itself
(`Software` tag), so tifffile reads the file as **two one-page series** and
`imread()` gives series 0. `imread(key=range(2))` or reading `pages[]` gives both,
exact.

#5 found this behaviour against a Bio-Formats-written specimen and flagged it as a
hazard. It is not hypothetical: it is on the fixture
[`first-milestones.md`](first-milestones.md) names for milestone 1, and Fiji reads
that file as a **two-slice stack**. So milestone 1's "open a 16-bit image" opens a
stack, and its `Image ▸ Type ▸ 8-bit` runs `ImageConverter`'s stack branch rather
than its single-image one. Whether the milestone keeps this fixture or takes one
plane of it is
[#29](https://github.com/aseeber/PyFiji/issues/29)'s to decide; that it is a
stack is not a matter of opinion.

## 5. PGM: exact, and exactly twenty lines

`tools/slice_survey.py`'s `read_pnm_by_hand` is byte-identical to `PGM_Reader` on
all 68 files. Three details are the whole job:

- **Big-endian samples.** netpbm stores the high byte first and ij1 agrees —
  `PGM_Reader.java:283`, commented `//big endian`. Read little-endian nothing
  crashes and nothing looks obviously wrong: 254 becomes 65024, which is a
  plausible 16-bit value. `test_a_little_endian_pgm_read_does_not_match_fiji` is
  the assertion that would survive no other way.
- **Comments anywhere in the header.** `#` to end-of-line is legal between any two
  header tokens; ij1 handles it with `StreamTokenizer.commentChar('#')`. These 68
  files have none and their header is exactly 19 bytes, which is precisely why a
  hard-coded 19 would pass every test that used only them.
- **`maxval` rescaling is asymmetric in ij1 and easy to reproduce wrongly.** The
  8-bit branch rescales to 0..255 by `maxval` (`:146`); the 16-bit branch
  (`:114-125`) does **not** rescale at all. These files are `maxval=65535` so the
  question does not arise for them — which is the reason to write it down now
  rather than discover it on a 12-bit camera's `maxval=4095`.

Pillow reads the same pixels and the wrong width: mode `I` is **int32**, so its
array is twice ij1's `short[]` and needs `.astype("<u2")`. Values exact, digest
not — reported as two columns rather than one verdict, because a reader that needs
a cast is a different answer from one that does not, and a silent int32 would
double a 1.6 GB stack's footprint.

**imageio is not installed in this repo's `.venv`**, though #5 names it for both
PGM and TIFF. Not a finding about imageio — a correction to the assumption that
#5's candidate list describes this environment. Its rows there stand; they were
measured in a different one.

## 6. A third reference nobody had to build

`zstack_index.csv` carries the acquisition tool's own `mean` and `max` per PGM.
That is the **instrument's** record of its own pixels, independent of Fiji and of
Python, so it settles a disagreement without either being the judge:

**68/68 files agree** — `mean` to two decimal places and `max` exactly — with the
hand-rolled read, and every `max` also equals Fiji's `dispMax`. Three independent
parties, one set of numbers. It cost one CSV parse.

## 7. Three of ij1's rough edges, measured on the way

All three are in [`slice-quirks.tsv`](slice-quirks.tsv) and asserted in
`tests/test_slice_readers.py`, because each was found while measuring something
else and each would otherwise be rediscovered.

### `Opener.types` is one entry short of `Opener`'s own constants

`Opener.java:30-34` declares twenty type constants and a `types` array of
**nineteen** names, with the comment `// don't forget to also update 'types'`
sitting on the same line. `"avi"` is missing, so every name from `AVI` upward is
off by one:

| type | `Opener.types[…]` reports |
| --- | --- |
| `AVI` = 16 | `"ojj"` |
| `OJJ` = 17 | `"table"` |
| `TABLE` = 18 | `"raw"` |
| `RAW` = 19 | **`ArrayIndexOutOfBoundsException`** |

`Opener.getFileFormat(path)` is `types[getFileType(path)]` (`:1293-1298`) and is
public API a macro can call, so **`getFileFormat` on a `.raw` file throws** and on
an `.avi` returns `"ojj"`. It is user-visible a second way: `Opener.java:333` logs
`types[fileType]` when Debug Mode is on. This ticket's own reference script hit it
— `slice-reference.tsv` records the index CSV's `typeName` as `raw` when its
`fileType` is `18`, which is `TABLE`. **Read `fileType`, never `typeName`.**

### The index CSV opens as a table whose header is the provenance comment

ij1 has no `#` comment convention for tables. `ResultsTable.open` on
`zstack_index.csv` gives **69 rows and 30 columns** whose headings are the run's
parameters (`# instrument`, `m06066`, `compensator`, …) and whose row 0 is the
real header padded with 18 `NaN` columns. Fiji opens the file and gets it wrong.
Not milestone 1's problem, and precisely the kind of defect
[ADR 0005](../adr/0005-fiji-window-target.md) says gets reproduced rather than
improved on if PyFiji ever opens a table.

### A sequence import keeps both sidecars and survives them anyway

`FolderOpener.trimFileList` excludes `.txt`, `.lut`, `.roi`, `.pty`, `.hdr`,
`.java`, `.ijm`, `.py`, `.js`, `.bsh`, `.xml`, `.rar`, `.h5`, `.doc` and `.xls`
(`FolderOpener.java:21`). Neither `.json` nor `.csv` is on that list, so both
sidecars survive the filter — and `StringSorter.sortNumerically` puts
`run_args.json` **first**.

It works regardless, and the reason matters: the dimension-establishing loop
(`FolderOpener.java:199-215`) scans until `openTempImage` returns non-null instead
of trusting `list[0]`, and the main loop skips nulls the same way. Measured on a
name-identical replica with 4×3 pixels — the filter and the sort are what is under
test, not the data. **Robust by construction, not by luck**, which is the part a
reimplementation could get wrong while still passing on this folder.

## 8. Weight, for the dependency decision this hands off

From #5's measurements, with **numpy alone** excluded as PyFiji's existing baseline —
see the correction in §1, which is why Pillow is a row here rather than the baseline:

| candidate | marginal | added deps | what it buys the slice |
| --- | --- | --- | --- |
| nothing | 0 MB | 0 | **all 68 PGM, exactly** — twenty lines of numpy |
| `tifffile` | 1.5 MB | 0 (numpy only) | the TIFF, and ImageJ-TIFF metadata Pillow does not read |
| Pillow | 15.1 MB | 0 | the TIFF too, both planes, exactly, after an int32 cast |
| `imagecodecs` | 68.1 MB | — | optional for tifffile; needed for LZW segments |

The slice's TIFF is **uncompressed**, so `imagecodecs` buys nothing here and
everything on a real microscope TIFF that uses LZW. That is the tension
[#31](https://github.com/aseeber/PyFiji/issues/31) resolved; this ticket only
establishes that nothing in the slice forces the choice.

> **#31 corrected the last row too.** `imagecodecs` is needed for **LZW only**, not
> for "compressed segments" generally: tifffile decodes Deflate through stdlib `zlib`
> and PackBits in pure Python, both exact and both with a horizontal predictor. And
> the Pillow row's cast is not a detail — mode `I` is int32, so an unguarded read
> doubles a 1.6 GB stack's peak footprint. See
> [`reader-packages.md`](reader-packages.md) §3.

## 9. What this does not say

- **Nothing about formats the slice does not contain.** Two of ij1's nineteen
  types are measured against real data here. The other seventeen rest on #5's
  readings.
- **Nothing about Pillow's TIFF support in general.** It read *this* file — 2 IFDs,
  uncompressed, no predictor, no ImageJ header — exactly. It does not read the
  ImageJ hyperstack metadata that `tifffile` does, and no claim here rests on it
  handling a compressed or multi-series TIFF.
- **Nothing about the 8-bit or ASCII PGM paths against real data.** They are
  asserted against bytes built in the test file, not against a file the team has.
- **Nothing about writing.** ij1 saves as well as opens.
- **No reader was built.** This ticket measured; `ij1/` gained nothing, and
  `python -m pyfiji` still cannot open a file. The reader is
  [#29](https://github.com/aseeber/PyFiji/issues/29)'s.
