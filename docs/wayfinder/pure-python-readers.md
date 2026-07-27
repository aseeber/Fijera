# Pure-Python image reading, against the formats Bio-Formats covers

Asset for [Map pure-Python image reading against the formats Bio-Formats covers](https://github.com/aseeber/PyFiji/issues/5).

Regenerate every number here with two commands. The first needs Fiji once; the
second never does:

```bash
java -cp "C:/Utility/Fiji.app/jars/*;C:/Utility/Fiji.app/jars/bio-formats/*" jdk.nashorn.tools.Shell tools/bf_reference.js -- build/bf-reference
```

```bash
python tools/reader_survey.py
```

Versions pinned throughout: **Fiji 2.14.0 / ij1 1.54p / Bio-Formats 7.0.0 /
`IO_-4.2.1.jar`**, the tree at `C:\Utility\Fiji.app`. Bio-Formats' registry is
read out of the installed `formats-api-7.0.0.jar`, not from its documentation
site, so the counts are this install's rather than the project's latest.

## 1. The question is narrower than it looks, because Bio-Formats is third in line

The ticket asks "without Bio-Formats, what can and cannot be opened?", which
reads as though Bio-Formats were the thing that opens files in Fiji. It is not:
it is the **third** of four fallbacks, and it is only reached for a file the two
before it declined.

| | what | how many | where |
| --- | --- | --- | --- |
| 1 | `ij.io.Opener.getFileType` — ij1's own magic-number and extension sniffing | **19** file types | `ij/io/Opener.java:30-34,1304-1428` |
| 2 | `HandleExtraFileTypes` — Fiji's own reader plugins | **29** delegate classes over 49 extensions | `IO_-4.2.1.jar` |
| 3 | Bio-Formats, via `IJ.runPlugIn("loci.plugins.LociImporter", path)` | **177** readers | `loci/formats/readers.txt` |
| 4 | SciJava `IOService` | last resort | `HandleExtraFileTypes.java:541-556` |

`HandleExtraFileTypes` says so itself, at the call site:

> `// try opening the file with Bio-Formats plugin - always check this last!`

So the set that *needs* Bio-Formats is what is left after two other layers, and
the set PyFiji must read is the union of 1 and 2 plus whatever of 3 the team
actually touches — which [Enumerate the team's Fiji workflows and choose the first slice](https://github.com/aseeber/PyFiji/issues/2)
decides and this ticket cannot.

**Layer 1 is not a fallback path, it is the common case.** `Opener` hands off to
Bio-Formats in exactly four places, all of them named in its source: `.msr`,
`.ome.tif`, `.flex`, and `.lsm` (that last to the LSM plugin, not Bio-Formats).
Everything else it recognises, it reads itself. The team's own
`~/.imagej/IJ_Prefs.txt` records `.tif`, `.pgm` z-stacks and an `.avi` — three
formats all in layer 1.

A version note, because it bit once already: the `HandleExtraFileTypes` source at
`fiji/IO`'s master dispatches on **49** extensions and the installed 4.2.1 on
**48**, master having added `.xyz`. Everything else matches, checked by reading
the compiled class's constant pool (Fiji's bundled Java is a JRE, so there is no
`javap`; a class file's UTF-8 constants need no tooling).

## 2. What ij1 reads without any plugin at all — and what PyFiji owes it

`Opener.types` (`Opener.java:33-34`), with the coverage verdict for each:

| ij1 type | recognised by | pure-Python | note |
| --- | --- | --- | --- |
| `TIFF` | `II*\0` / `MM\0*` | **tifffile** | 14 named TIFF dialects, including ImageJ hyperstacks |
| `TIFF_AND_DICOM` | `DICM` at 128 *and* a TIFF header | tifffile + pydicom | GE Senographe; needs both, in that order |
| `DICOM` | `DICM` at 128, `.dcm`, or an ACR/NEMA first tag | **pydicom** | measured below |
| `FITS` | `SIMP`, `.fts.gz`, `.fits.gz` | astropy.io.fits | |
| `PGM` | `P1`–`P6` | imageio / Pillow | the team has these |
| `JPEG` | `\xff\xd8\xff` | imageio / Pillow | |
| `GIF` | `GIF8` | imageio / Pillow | |
| `PNG` | `\x89PNG` | imageio / Pillow | measured below |
| `BMP` | `BM`, `.dib` | imageio / Pillow | |
| `AVI` | `.avi` | imageio-ffmpeg | ij1 has its own `AVI_Reader`; the team has one |
| `ZIP` | `.zip` | `zipfile` + tifffile | a TIFF inside a zip |
| `LUT` | `.lut` | — | ij1's own 768-byte or text LUT; a transcription, not a reader |
| `ROI` | `Iout` | **roifile** | already a pure-Python package |
| `RAW` | `.raw` | `numpy.fromfile` | ij1 asks the user for the layout |
| `OJJ` | `ojj\0`, `.ojj` | — | ObjectJ project; out of scope until a slice asks |
| `TABLE` | `.xls`, `.csv`, `.tsv` | `numpy` / `csv` | a `ResultsTable`, not an image |
| `TEXT` / `JAVA_OR_TEXT` | first 10 bytes printable, or a source extension | n/a | text window or the editor |
| `CUSTOM`, `UNKNOWN` | — | n/a | the hand-off points |

**Nothing in layer 1 lacks a pure-Python path for its pixels.** The work there is
not a survey question at all — it is transcription, because ij1's `TiffDecoder`
and `FileOpener` produce a *specific* `ImagePlus` with a specific calibration,
display range and LUT, and tifffile produces a numpy array. Which of the two
shapes PyFiji stores is
[Decide how images, stacks, calibration, and ROIs are represented](https://github.com/aseeber/PyFiji/issues/6)'s
question, not this one.

## 3. Bio-Formats' 177 readers, classified per reader

From `tools/reader_survey.py`, joining a per-reader-class table against the
installed registry — so a reader the table forgot is reported as unclassified
rather than absorbed into a percentage:

| verdict | readers | share | meaning |
| --- | --- | --- | --- |
| **full** | 61 | 34.5% | pixels and the metadata this ticket asked about |
| **pixels** | 17 | 9.6% | pixels yes, metadata partial or single-series only |
| **metadata** | 1 | 0.6% | metadata only (`OMEXMLReader` → `ome-types`) |
| **none** | 98 | 55.4% | no pure-Python path found |

Twenty-four packages carry the 79 covered rows. Three caveats on the arithmetic,
all of which flatter nothing:

- The 177 includes `FakeReader`, which is Bio-Formats' own test fixture rather
  than a format, and `FilePatternReader` / `URLReader`, which are dispatchers.
- **Only 8 of the 177 are measured** — Bio-Formats writes fifteen formats
  (`loci/formats/writers.txt`), so a specimen exists for those and for nothing
  else. Every other row is a reading of the candidate package's own
  documentation or source. The two rungs are reported separately and never
  averaged.
- `tifffile` alone accounts for 37 of the 61 full rows, because Bio-Formats'
  registry is 40-odd TIFF dialects wearing vendor names. That is a real
  concentration of risk and a real economy at once.

The 98 without a path are, with few exceptions, single-instrument formats:
Deltavision, Volocity, Openlab, PerkinElmer, InCell, Operetta, Columbus,
CellVoyager, SlideBook, TillVision, Imspector, OIR, ZeissZVI, and eighty more.
**`ICS` is among them**, which matters because it is the one format in this
survey that Bio-Formats can write and nothing in Python can read.

## 4. Measured: nine formats Bio-Formats wrote, read back by both

`tools/bf_reference.js` drives `FakeReader` at 64×48, **two series × 5 z × 3 c ×
2 t, uint16**, with a 0.325 µm pixel and 1.5 µm z, then writes it through
Bio-Formats' own writers. An 8-bit single-timepoint specimen exists too, because
`DicomWriter` refuses multiple timepoints and `AVIWriter` and `JPEGWriter` refuse
anything but 8-bit — and DICOM and AVI are both layer-1 formats, so writing them
off was not an option.

### Bio-Formats reading its own output first

Three of its own writers lose something before Python is involved, and without
this pass all three would have been filed against a Python reader. The full
table, with a per-plane MD5 for every series, is committed as
[`bf-readback.tsv`](bf-readback.tsv) alongside the OME-XML Bio-Formats derived
([`bf-ref-omexml.xml`](bf-ref-omexml.xml)) — the specimens themselves are
regenerable in seconds and land in gitignored `build/`, but these two are the
part that has to survive on a machine with no Fiji:

| file | Bio-Formats reads it back as | loss |
| --- | --- | --- |
| `ref.ome.tif` | 2 series × 30 planes, z5 c3 t2 | **none — the only format that survived whole** |
| `ref.ome` | 2 series × 30 planes, z5 c3 t2 | none (base64 in XML, 499 KB) |
| `ref.ics` | 1 series × 30 planes | **30 planes: the writer kept only the last series** |
| `ref.tif` | 1 series × 60 planes, z1 c1 **t60** | z/c/t; see below |
| `ref.png` | 1 series × 60 planes, z1 c1 t60 | z/c/t |
| `ref8.dcm` | 5 planes, z5 | none |
| `ref8.ics` | 5 planes, z5 | none |
| `ref8.tif` | 5 planes, z5 | none |
| `ref8.avi` | 5 planes, t5, interleaved RGB | z/c/t; greyscale stored as RGB |
| `ref8.jpg` | 1 plane | **4 planes, and the survivor is altered — lossy** |

**The plain TIFF is the interesting one, and it points at ij1.** Bio-Formats'
`TiffWriter` wrote an *ImageJ hyperstack header* —
`ImageJ=\nhyperstack=true\nimages=30\nchannels=3\nslices=5\nframes=2` — into a
file with **60** pages. The header describes series 0 and the second series' 30
planes are appended unlabelled, so the file contradicts itself. Both readers work
around it, differently: Bio-Formats ignores its own header and reports 60
timepoints; tifffile trusts the header, fails to reshape, warns, and falls back
to a flat 60 planes. Either way all 60 planes are recoverable and exact.

Two things follow. Bio-Formats **cannot** put two series in a plain TIFF and
writes one anyway. And the interchange it reaches for when there is no OME
container is **ij1's own ImageJ-TIFF convention** — which tifffile speaks
natively, and which is the convention the team's own files are already in.

### What each candidate makes of them

`planes` is how many came back against the specimen; `content` is how many of
those are byte-identical to a source plane, **as a multiset**; `order` is whether
the sequence matches the file's own order. Three columns because a reader can
return every pixel in a different axis order and that is not a defect (see §7).

| reader | file | planes | content | order | calibration | series |
| --- | --- | --- | --- | --- | --- | --- |
| **tifffile** | `ref.ome.tif` | 60/60 | 60/60 | exact | 0.325 µm from `XResolution` | **2, both read** |
| **tifffile** | `ref.tif` | 60/60 | 60/60 | exact | ImageJ header, `images=30` | 1 |
| **tifffile** | `ref8.tif` | 5/5 | 5/5 | exact | ImageJ header + resolution | 1 |
| **imageio** | `ref.ome.tif` | 60/60 | 60/60 | exact | — | flat |
| **imageio** | `ref.tif` | 60/60 | 60/60 | exact | — | flat |
| **imageio** | `ref.png` | 60/60 | 60/60 | exact | — | flat |
| **imageio** | `ref8.avi` | 5/5 | 5/5 | exact | — | needs `imageio-ffmpeg` |
| **imageio** | `ref8.jpg` | 1/5 | 0/1 | 0/1 | — | lossy, as written |
| **imageio** | `ref8.dcm` | — | — | — | — | **refuses a valid uncompressed DICOM** |
| **imageio** | `*.ics` | — | — | — | — | no backend |
| **pydicom** | `ref8.dcm` | 5/5 | 5/5 | exact | **0.325 µm / 1.5 µm** | 1 |
| **pyometiff** | `ref.ome.tif` | 30/60 | 30/30 | 30/30 | 0.325/0.325/1.5 | **1 — first only** |
| **pyometiff** | `*.tif` (plain) | — | — | — | — | `AttributeError`, no OME-XML |
| **ome-types** | `ref.ome`, `ref.ome.tif` | metadata only | | | 0.325/0.325/1.5, XYZCT | **2, 3 channels** |
| **bioio** | `ref.ome.tif` | 60/60 | 60/60 | exact | 0.325/0.325/1.5 | **2 scenes** |
| **bioio** | `ref.png` | 60/60 | 60/60 | exact | none | 1 |
| **bioio** | `ref8.avi` | 5/5 | 5/5 | exact | none | 1 |
| **bioio** | `ref8.tif` | 5/5 | 5/5 | exact | none | 1 |
| **bioio** | `ref.tif` (plain) | — | — | — | — | **`ValueError` where tifffile recovers** |
| **bioio** | `*.ics`, `*.dcm`, `*.ome` | — | — | — | — | `UnsupportedFileFormatError` |

Four readings worth carrying forward:

- **OME-TIFF is the only format that survives the whole specimen**, and three
  independent Python readers recover it exactly: pixels, order, two series,
  channel count and all three physical sizes.
- **`tifffile.asarray()` returns series 0 only** — 30 of 60 planes, silently, with
  `len(TiffFile.series) == 2` sitting right there. Asked per series it is 60/60
  exact. Any code that reads a multi-series file must pass `series=`. **This is
  the one finding here that has since fired on the team's own data**: the fixture
  milestone 1 names has two pages carrying their own shapes, so `imread()` hands
  back one plane of two and Fiji reads a two-slice stack
  ([`slice-readers.md`](slice-readers.md) §4).
- **`pydicom` recovers the calibration and imageio cannot open the file at all.**
  The calibration is not a top-level attribute: Bio-Formats writes slide
  microscopy (`Modality=SM`), so it lands in `PixelMeasuresSequence` nested in
  the per-frame functional groups, and a top-level `ds.PixelSpacing` reports it
  absent. imageio's own DICOM reader rejects transfer syntax
  `1.2.840.10008.1.2.1` — Explicit VR Little Endian, which is *uncompressed* —
  with a message that says it only reads uncompressed data.
- **ICS has no pure-Python reader**, confirmed from both ends: nothing here opens
  it, and it is in the 98.

## 5. Weight, and the one candidate that breaks the hard constraint

On-disk, with **numpy + Pillow (58.2 MB) excluded** as PyFiji's existing
baseline — otherwise every row reads as 44 MB about a 1.2 MB reader:

> **Corrected 2026-07-27 by [#31](https://github.com/aseeber/PyFiji/issues/31): Pillow
> was never part of PyFiji's baseline.** `pyproject.toml` shipped PySide6-Essentials and
> numpy; Pillow was a `tools` extra, imported nowhere in `src/`, and being importable in
> the repo's `.venv` is not the same thing. So Pillow's own **15.1 MB** belongs in the
> marginal column, which matters because it was being weighed against `tifffile`'s 1.2.
> Every *other* row below stands — they exclude numpy too, and numpy really is baseline.
> `CONTEXT.md`'s fourteenth caution, and [ADR 0012](../adr/0012-reader-packages.md).

| candidate | itself | marginal | added deps | the dependency that dominates |
| --- | --- | --- | --- | --- |
| `tifffile` | 1.2 MB | **1.2 MB** | 0 | — |
| `imageio` | 1.3 MB | 1.3 MB | 0 | — (`imageio-ffmpeg` adds 87.7 MB) |
| `roifile`, `liffile`, `sdtfile` | 0.1 MB | 0.1 MB | 0 | — |
| `mrcfile` | 0.2 MB | 0.2 MB | 0 | — |
| `readlif` | 0.1 MB | 0.8 MB | 3 | beautifulsoup4 |
| `zarr` | 1.0 MB | 3.1 MB | 3 | numcodecs |
| `h5py` | 7.9 MB | 7.9 MB | 0 | — |
| `pydicom` | 8.4 MB | **8.4 MB** | 0 | — |
| `nibabel` | 9.1 MB | 9.8 MB | 4 | — |
| `ome-types` | 1.0 MB | 10.0 MB | 7 | pydantic-core 5.6 MB |
| `nd2` | 0.3 MB | 18.9 MB | 21 | dask |
| `czifile` | 0.2 MB | 69.5 MB | 2 | **imagecodecs 68.1 MB** |
| `bioio` + 7 plugins | 0.2 MB | 69.9 MB | 32 | **pandas 38.9 MB** |
| `pyometiff` | 0.1 MB | 78.0 MB | 3 | **imagecodecs 68.1 MB** |
| `pylibCZIrw` | 3.2 MB | **101.8 MB** | 4 | **cmake 98.1 MB, a runtime dependency** |

Notes a packaging decision turns on:

- **`pylibCZIrw` declares `cmake` in `Requires-Dist`.** 98.1 MB of build tool
  installed as a runtime dependency, for a wheel that needs no compiler.
  `czifile` is the pure-Python alternative and costs imagecodecs instead.
- **`imagecodecs` (68.1 MB) is optional for tifffile and required by others.**
  tifffile needs it only for compressed segments — LZW, JPEG-in-TIFF, Deflate —
  which real microscope TIFFs routinely use, so it is optional in name and
  likely mandatory in practice.
- All eighteen candidates **co-install and co-import** on Python 3.10 in one
  environment, verified rather than assumed.
- **zarr is version-forked by Python.** The repo runs 3.10, where zarr resolves
  to **2.18.3**; zarr 3 needs 3.11+. tifffile's own requirements say *"Zarr 3 is
  not compatible"*, so 3.10 is currently the consistent choice and not merely
  the installed one.
- Everything here ships **Windows wheels** and needed no compiler.

### `bioio-bioformats` does not bundle Java. It downloads it.

The ticket asked whether any candidate "quietly bundles Java — which would
violate the map's hard constraint". One does worse than bundle it. `bioio-bioformats`
2.0.0 pulls `scyjava`, `jgo` and `jpype1` (which ships `org.jpype.jar`), imports
cleanly with no JVM present, and then **on the first read provisions one over the
network**:

| what appeared | where | size |
| --- | --- | --- |
| Zulu **JRE 11.0.31** | `%LOCALAPPDATA%\cjdk` | 119 MB |
| Bio-Formats **8.5.0** jars, 63 of them | `~\.m2\repository` | 54 MB |
| the same jars again, as a `jgo` env | `~\.jgo` | 52 MB |

Roughly 225 MB, unpinned, fetched at run time, on a machine with no `java` on
`PATH` and `JAVA_HOME` unset. It then read `ref.ome.tif` correctly. Two reasons
that is worse than bundling rather than better: it needs a network at first use,
and it resolves **Bio-Formats 8.5.0** where the team's Fiji bundles **7.0.0** —
so it is not even a faithful stand-in for the thing being replaced. Ruled out by
[the map's hard constraint](https://github.com/aseeber/PyFiji/issues/1), and
`tools/reader_survey.py` prints `JVM in closure` per candidate so the check is a
command.

## 6. What this does not say

- **Nothing about the team's actual files** — and that gap is now closed
  elsewhere, not here. [`slice-readers.md`](slice-readers.md) measures the slice's
  own 71 files against this same three-column method
  ([Verify the slice's own files open under the surveyed pure-Python readers](https://github.com/aseeber/PyFiji/issues/28)):
  every one is layer 1, every plane comes back byte-identical to Fiji's, and the
  slice needs no dependency this survey did not already weigh. Read that for the
  team's data and this for the format space around it. `IJ_Prefs.txt` names
  `.tif`, `.pgm` and `.avi` — all layer 1 — and holds 24 `.bioformats.*` keys with
  `firstTime=false`, which says the importer's options have been persisted at
  least once but not which files went through it.
- **Nothing about 169 of the 177 readers at rung 1.** Bio-Formats writes fifteen
  formats, so eight of its registry are measured here and the rest are source
  readings. Which of the 98 uncovered formats matters is a question about the
  slice, not about Python.
- **Nothing about pixel *fidelity* past exact equality.** Every measured row is
  byte-identical or explicitly not; nothing here says whether a *lossily* decoded
  plane would be acceptable, and nothing here touches
  ij1's own decode quirks (see the map's *Numeric fidelity of algorithms*).
- **Nothing about writing.** ij1 saves as well as opens, and the save side is
  untouched.

## 7. One method note, because it produced a false finding first

The first draft of `tools/reader_survey.py` compared planes as an ordered
sequence and scored `bioio` **6/30** on an ImageJ hyperstack. That looked like a
Z↔C transposition and 6 is exactly what a transposition on a 5×3 grid yields, so
it was nearly written down as a bioio defect.

It is not one. `bioio` returns **TCZYX** where an ImageJ hyperstack is **TZCYX**;
every plane is in the right place under its own axis labels. Building a specimen
whose planes each carry their own `(t, z, c)` in their pixel values and reading
the index back out refuted the hypothesis in one run — `bioio[t=1,c=2,z=3]` holds
132, which is correct and not the 123 a transposition would give.

So the comparison was the defect: it **modelled** the other library's axis order
instead of measuring it. That is [#18](https://github.com/aseeber/PyFiji/issues/18)'s
lesson met from a new direction — there it was Python's banker's rounding standing
in for Qt's, here an assumed axis order standing in for bioio's. The fix is the
three columns in §4: `content` throws order away and `order` reports it
separately, so neither question can hide inside the other.

Two smaller instances of the same shape, both caught the same way: a "planes
lost" note that fired on every multi-series file because it counted per row
rather than per file, and a DICOM calibration read as absent because the probe
looked only at top-level attributes when Bio-Formats had nested it one level
down. In all three the first reading was wrong and the file itself settled it.
