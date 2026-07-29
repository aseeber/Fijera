# `File ▸ Import ▸ Image Sequence…` — the sequence

What the team's own Fiji makes of importing a folder, measured rather than read, and the
four places where a plausible transcription of the *outcome* diverges from the
behaviour. Findings for [#41](https://github.com/aseeber/PyFiji/issues/41).

| | |
| --- | --- |
| Reference | [`tools/import_reference.js`](../../tools/import_reference.js), one launch |
| Read back by | [`tools/import_survey.py --check`](../../tools/import_survey.py) |
| Asserted by | [`tests/test_import_sequence.py`](../../tests/test_import_sequence.py) |
| Assets | `import-menu.tsv`, `import-filter.tsv`, `import-sequence.tsv`, `import-labels.tsv`, `import-quirks.tsv` |
| Also asserted against | `zproject-source.tsv` — the 17 source digests, written by [#35](https://github.com/aseeber/PyFiji/issues/35) |

`IJ_Prefs.txt` came back byte-identical (`d1fc18b3…`), as it has for every launch: the
script exits through `halt(0)`, and `.import.sequence.dir` was read at entry and at exit
to check that neither door wrote it.

## 1. Four premises the ticket had, and where each ended up

The ticket named four decisions. Measuring first moved all four, and two of them stopped
being about what the ticket thought.

### The dimension-establishing loop does not establish the dimensions

`FolderOpener.java:200-215` scans to the first file that **opens** — not `list[0]` — and
sets `width`/`height` from it. Then `:257-258`, on the first file the *main* loop opens,
assigns both again. The main loop starts at `list[start-1]`, so the two are different
files whenever `start > 1`, and **the first loop's size is dead**.

Measured with `start=3`, which puts the folder's one deconvolved TIFF first:

```
start=3   →  2 slices at 2048x2048, and 15 Log lines reading
             "z35500_green_cam0.pgm: wrong size; 2048x2048 expected, 4302x2862 found"
```

The reference size inverted, and the fifteen PGMs became the wrong-sized files. So the
first loop's live products are only three: the `width==0` "no images here" error,
`bitDepth`/`defaultBitDepth`, and the DICOM sniff. A PyFiji that took its reference size
from the loop that looks like it computes one passes #35's case and gets this one exactly
backwards.

It is also the only case in evidence that reaches the `stackSize>1` label arm, since the
TIFF has two pages: its labels come back `…tif:1` and `…tif:2`.

### `getFilteredList`'s regex arm is not an `else`

```java
if (isRegex && containsRegex(list[i],filter,legacy))  filteredImages++;
else if (list[i].contains(filter))                    filteredImages++;
else                                                  list[i] = null;
```

`isRegex` does not switch arms, it **adds** one — and it adds it *after* the parentheses
have been stripped off `filter` (`:657-660`). So a name the regex rejects still gets a
plain substring test against the paren-free filter. Measured:

| filter | title | kept |
| --- | --- | --- |
| `green_cam0` | `Sequence Reader` | 18 |
| `(green_cam0\.pgm$)` | `Sequence Reader` | **17** |
| `(green_cam0)` | `Sequence Reader` | 18 |
| `(green_cam0)` | `Sequence Reader(legacy)` | **18** |
| `([)` | `Sequence Reader` | 71 |
| `""` / `"*"` / null | `Sequence Reader` | 71 |

The legacy row is the one that settles it. Legacy is `name.matches(regex)`, a
whole-string match, which is false for every name here — and eighteen survive anyway,
through the substring arm. A transcription written as `if isRegex: … else: …` returns
`None` there and pops ij1's "None of the file names contain…" error.

Two smaller things in the same method. `""` and `"*"` both become **no filter**, so `*`
is not a glob. And a malformed regex is caught and returns **true** (`:697-704`), so
every name is kept and the only record is a status-line message.

### The size skip, and why the count cannot show it

The ticket was right that the milestone reaches 17 slices by *skipping* a file, and #35
already had the Log line. What #41 adds is a case where the two candidate
transcriptions produce identical stacks:

| case | slices | w×h | range | Log |
| --- | --- | --- | --- | --- |
| `filter=green_cam0` | 17 | 4302×2862 | 244..2966 | 1 line |
| `filter=(green_cam0\.pgm$)` | 17 | 4302×2862 | 244..2966 | **empty** |

Every other column agrees. So "filter harder and get 17" passes nine columns out of ten,
and the tenth is a Log nobody was asserting. `tests/test_import_sequence.py` asserts
`IJ.logs` for all nine sweep cases for that reason.

### The slice labels are blank because of PGM

#35 recorded `getSliceLabel(1)` as the **empty string** and the natural reading was "the
import does not label its slices". The source chain says otherwise: `label =
imp.getTitle()` (`:304`) reaches `stack.addSlice(label2, ip)` (`:368`) unless
`useInfo(getSliceLabel(1))` replaces it, and `useInfo(null)` is false.

The measurement, link by link:

```
openTempImage getTitle()          [z35000_green_cam0.pgm] len=21
getProperty(Info)                 <null>
getProp(Slice_Label)              <null>
getStack().getSliceLabel(1)       [] len=0        ← not null
useInfo(getSliceLabel(1))         [true] len=4
useInfo("")                       [true] len=4
useInfo(null)                     [false] len=5
```

`useInfo` is `info!=null && !(startsWith("Software")||startsWith("ImageDescription"))`
(`:521-522`), which is **true for the empty string**. And the empty string comes from
`PGM_Reader.openFile`, which calls `stack.addSlice("", ip)` at four sites
(`PGM_Reader.java:117-118,122-123,148-149,170-171`) — not `null`, and not the file's
name.

So the blank labels are **PGM's** doing and not `FolderOpener`'s. A folder of TIFFs whose
labels are null keeps its filenames, and the fixture's own 2-page TIFF shows the other
branch of the same `if`. That is a different fact from "the import does not label
slices", and only the chain distinguishes them: a `""`, a `None` and a dropped TSV
column print identically.

## 2. `File ▸ Import` has 53 rows

`#40` registered `Image Sequence...` and left the submenu empty, because no measurement
covered what Fiji puts there. It does now, and the answer is the largest thing Fiji adds
to any ij1 menu:

| | rows |
| --- | --- |
| `IJ_Props.txt`'s `import01`-`import12` | 12 |
| Fiji's own | **41** |
| of which separators | 3 |
| of which submenus | 1 (`QuickPALM`) |
| total | **53** |

Which matches CONTEXT.md's note that `File ▸ Import` is Fiji's longest menu at 1384 px.
`Import` is `File`'s sixth row (index 5 of 23), and the 41 injected rows fall into three
separator-delimited blocks: every bundled reader, then Bio-Formats' four, then
`Image... ` and `BigDataViewer...`.

**How the twelve are read is worth one line of its own.** `Menus.java:118` is
`getMenu("File>Import", true)`, and the `readFromProps` flag is what routes `getMenu`
into `addSubMenu` (`:874-875`). So the same loop that builds `Image ▸ Stacks` builds this
— without `addSubMenu` being called by name anywhere near the File menu. Four other
submenus take that route and are deliberately still unbuilt, because nothing has measured
them: `File>New`, `File>Open Samples`, `File>Save As` and `Image>Adjust`.

**Three, as of [#47](https://github.com/aseeber/PyFiji/issues/47).**
`docs/wayfinder/open-samples-menu.tsv` measured `File ▸ Open Samples` and it is built:
thirty `open01`-`open30` rows through this same loop, at `Menus.java:114`. See
[`open-samples.md`](open-samples.md) — including the part that should change how the
remaining three are read, which is that this submenu turned out to have **three
separators** where two documents said it had none.

**And "four other" was never the count**, as
[#51](https://github.com/aseeber/PyFiji/issues/51) found while correcting the same sentence
in `ij1/menus.py`: `getMenu(path, true)` appears **26 times** in `Menus.java` (`:111`-`:255`).
PyFiji reads five of the twenty-six through this loop, so **twenty** are unbuilt rather than
three, and `Image ▸ Lookup Tables` is a twenty-first whose rows are on screen from a measured
list instead. The three named above are the ones on the two menus this document touches, not
the remainder — which matters for planning, because the props loop is how most of ij1's tree
is built and each of the twenty is a submenu already reachable by the mechanism `File ▸ Import`
proved.

Every row's props value was dumped alongside it, so "Fiji injected this row" is a
subtraction rather than a claim: rows 13-53 have **no** `importNN` value at all, which
also means nothing in ij1 names their classes and they cannot be refused by name. The
eleven unbuilt ij1 rows can, and are.

Two shapes of trailing space, both load-bearing and one transcribed wrong at the first
attempt: `FIB-SEM ...`, `MRC Leginon ...`, `PDF ...`, `DAT EMMENU ...` and `Nrrd ...`
put the space *before* the ellipsis; `Image... `, `LUT... ` and five more of ij1's own
put it after.

## 3. What the import does, and what it refuses

Built: all three filter arms, the case-insensitive numeric sort, `start`/`count`/`step`
with their clamps, the size skip and its Log line, the global display range, `trimTitle`,
the `stackSize>1` label suffix, and `imp.show(time)` at the end.

Refused by name, each where ij1 branches:

| answer | what it needs |
| --- | --- |
| `Use virtual stack` | `VirtualStack` / `FileInfoVirtualStack`; ADR 0007's `FilePlanes` is the seam |
| `Open as separate images` | the above, plus `openAsSeparateImages` and its >100 confirmation |
| `Scale` < 100 | `ImageProcessor.resize` — bilinear plus a separate averaging pass when downsizing |
| `Type:` ≠ `default` | see below |
| DICOM, twice | ADR 0012 has no DICOM reader |
| an `Overlay` on any file, `RoiSet.zip` | no `Overlay` construction, no ROI reader |

### `Type:` produces a stack that contradicts itself

`stack.setBitDepth(bitDepth)` at `:283-284` is the only thing the `Type:` choice does for
a non-DICOM folder — and it converts nothing, because `ImageStack.getProcessor`
dispatches on the **pixel array's runtime type** (`ImageStack.java:262-288`). Measured:

```
bitdepth=32  →  17 slices, imp.getBitDepth() == 32, range 244..2966
                over seventeen unconverted 16-bit planes
```

ADR 0007 makes that state unrepresentable — `ImagePlus` raises when `dtype` and
`image_type` disagree, which is the check that makes `c×z×t ≠ stackSize` impossible — so
#41 refuses rather than weakening it. The refusal fires at the condition that actually
produces the contradiction, `bitDepth2 != bitDepth` in the slice loop, which also catches
a **mixed-depth folder** under `Type: default`.

**And the first live run of the import is what found the right condition.** The guard was
first written against `bit_depth != 0`, reading `:283-284`'s own `if (bitDepth!=0)` — and
it fired on every import, because the dimension loop has already made `bitDepth` non-zero
by then. `setBitDepth` always runs and therefore marks nothing. `defaultBitDepth` is the
field that distinguishes the two cases, and only the macro Recorder reads it.

## 4. Six smaller findings

**`Tools.rank` is case-insensitive.** `sortNumerically` → `rank(paddedList)` →
`compareToIgnoreCase` (`Tools.java:308`), which nothing about the name suggests. So a
folder mixing `A.tif` and `a.tif` sorts differently from `Arrays.sort`. The comparator is
stable (TimSort on `Integer[]`), so names that fold equal keep their input order.

**The padding is per *ordinal*, not global.** Each name's *n*-th digit run is padded to
the widest *n*-th run in the set: `a1b22` and `a11b2` become `a01b022` and `a11b002`,
which is what puts `a2b111` between them. `maxNums = maxLen/2 + 1` is exactly enough and
the `+1` is why — a name with *k* runs needs 2k−1 characters, and one with anything after
its last run needs 2k, so the pad loop can never advance past the array.

The fixture folder cannot test any of this: its z values are all five digits, so numeric
and lexical order agree and #35 measured them agreeing. Three synthetic cases carry it.

**The stride counter advances before the size check.** `(counter++ % step) != 0`
(`:238-239`) runs at the top of the iteration and the wrong-size `continue` is at `:301`,
so a skipped file still consumes its place. With 18 names, one bad size at index 2 and
`step=2`: 9 taken, 8 kept. Measured.

**`count` bounds slices added, not files walked** (`:369-371`), so `count=5` stops after
five *slices* — and its display range is 245..2966 where the full 17 give 244..2966,
because the range accumulates across whatever was read.

**The escape flag is reset before the loop** (`:195`), so a stale Escape from an earlier
command cannot cancel an import. The poll (`:372`) is *after* a slice is added and after
the `count>=nFiles` test, so an interrupted import keeps what it already read — which is
`Opener.openTiffStack`'s opposite, where Escape returns null and there is no image at
all.

**`trimTitle` strips one separator, prefers the backslash, and drops a trailing colon.**
`C:\` becomes `C`. Measured, five cases.

## 5. What the whole folder actually imports as

The map's fog said the fixture folder imported whole "is a hyperstack". It is not:

```
no filter  →  68 slices, 4302x2862, 16-bit, range 243..3010, nC,nZ,nT = 1,68,1
              isHyperStack: false, and one Log line
```

`FolderOpener` never calls `setDimensions`, so four channel/camera combos give one z axis
of 68 — 71 entries less two sidecars that fail to open and one file skipped for its size.
**Two different skip reasons from the same loop, and only one of them logs.** `#39`'s
4c × 17z × 1t is a shape a test builds by hand, not one this import produces.

## 6. `getFileType`'s whole switch, and the null/raise split

`open_temp_image` had to tell two facts apart that PyFiji previously collapsed into
`UNKNOWN`: *ij1 has no reader for this either* and *ij1 opens this and PyFiji has not
built it*. So `getFileType`'s twenty types are all transcribed now, and:

* a type `openImage` sends to a reader (`READER_TYPES`) that PyFiji lacks **raises**,
  naming the format — a folder of JPEGs stops loudly instead of importing nothing;
* everything else returns `None`, which the import treats as "skip this file".

The fixture folder's two sidecars are one of each non-reader kind, for two different
reasons: `run_args.json` is `TEXT` (the printable-prefix arm, which needs **ten** bytes —
an 8-byte file is `UNKNOWN`) and `zstack_index.csv` is `TABLE` (a suffix, tested above
`TEXT` and after the lowercasing at `:1355`). Both come back null; the import skips both;
neither logs.

Two ij1 oddities carried rather than fixed. `Opener.types` has nineteen entries for
twenty constants — `AVI=16` has no name, so every type from it reads back as its
successor and `RAW` is off the end; `type_name` reports `"?"` there rather than throwing.
And ij1's own two comments in `getFileType` are swapped: `// Big-endian TIFF ("MM")` sits
above the `II` test.

**Three `NotTranscribed` classes existed and only one was caught.**
`image_converter`, `opener` and `pgm_reader` each defined an independent
`NotImplementedError` subclass of that name, and `Executer.run` catches
`image_converter`'s to report a PyFiji shortfall in words rather than as an ij1 exception
report. That cost nothing while nothing reachable from a command raised the other two.
`Image Sequence...` reaches both, so `opener` and `pgm_reader` now **subclass**
`image_converter`'s. Latent for four tickets, and #41's decision is what fired it.

## 7. Mutation testing

34 mutations over the new rules — and **the harness was the first thing that had to be
fixed**. Two rounds over the same set both scored 27/34 and disagreed about *six*
mutations, which cannot happen from adding tests between rounds: adding tests turns
survivors into kills, never the reverse. The harness was running a five-file subset with
`-x`, and both halves of that decide outcomes. `-x` stops at the first failure, so which
file fails first matters and a witness can sit behind an unrelated failure; a subset scores
a mutation as surviving whenever its only witness lives outside the subset. Several of
these tests also share process-global state — `IJ.logs`, macro options, preferences, the
two module-level statics `showDialog` writes — so a subset is a *different fixture*, not a
smaller suite.

Re-run against the whole suite with no `-x`: **31/34 killed**, and the three survivors are
all lines that provably do nothing.

**Two of the mutations were badly constructed**, which triage found before the harness
problem did. "The rank is case-sensitive" replaced only the `upper()` stage of
`compareToIgnoreCase`'s two-stage fold, leaving the `lower()` stage still folding — a no-op
dressed as a mutation. "Count is tested before a slice is added" added a `count > nFiles`
break beside the existing `count >= nFiles` one, which can never fire. Retargeted to the
whole comparator and to the bound itself.

**Six real gaps, each needing an input where the two candidate rules disagree** — the
sixteenth caution applied to the mutation rather than to the rule:

| rule | the input that separates it |
| --- | --- |
| the comparator's length tail | one name a prefix of another — `z1.pgm` beside `z1.pgm.bak` |
| `replaceAll(…).length()!=length()` is not a search | a pattern that can *only* match empty: `q*` against names with no `q`. `x*` does not qualify — it deletes the real `x`s in `xabcx.tif` |
| `trimTitle` strips **one** separator | a doubled one: `C:/a/b//` → `""`, where `rstrip` gives `b` |
| the `<=15` slice-label bound | a multi-page file with labels of exactly 15 and 16 characters, written as an ij1-header TIFF — the folder's own 2-page TIFF has null labels and only reaches the numeric fallback |
| the ten-byte printable prefix | a **nine**-byte printable file, which is `UNKNOWN` where a ten-byte one is `TEXT` |
| `.MSR` is matched on the **raw** name | a mixed-case `.Msr`, which matches neither `endsWith` and falls through to the TIFF bytes — `:1323` sits above the lowercasing at `:1355` |

And `directory`'s trailing separator, which is a different shape again: load-bearing in ij1,
where every path below it is string concatenation, and **not** here, where `pathlib` joins
either way. So the only thing the line still decides is the value `Prefs.set` stores and
every refusal message prints, which is what the test asserts.

### The three survivors, and why each is left alive

- **`filter.length()>=2`** (`:657`) is implied by its own neighbours: no one-character
  string can both start with `(` and end with `)`, so the length test can never be the thing
  that rejects a filter.
- **`nFiles = list.length` is assigned twice**, at `:197-198` under `nFiles==0` and at
  `:227-228` under `nFiles<1`, with nothing between them reading it — so breaking the first
  is repaired by the second.
- **The display-range guard** (`:378-379`) sets the range for 16- and 32-bit only, and the
  `else` is indistinguishable from the `then` for every other type. `_min`/`_max` are seeded
  from the first file's own display range, and for `GRAY8`, `COLOR_256` and `COLOR_RGB` that
  is a **fixed 0..255** — `ByteProcessor` and `ColorProcessor` have plain field initialisers
  where `ShortProcessor.getMin` scans (#29 pinned this). Accumulating over the planes can
  only stay inside 0..255, and `resetMinAndMax` on those types *is* `setMinAndMax(0,255)`.
  So both arms produce the same range, always.

  This is the "inputs where the two rules agree" trap sprung a second time, and while
  writing the test meant to avoid it: an 8-bit folder cannot separate the arms, because the
  quantity the test would compare is fixed by the pixel type rather than by the pixels. The
  test stays, because pinning an 8-bit import at 0..255 is worth having on its own.

Each is reproduced as ij1 wrote it with the redundancy named, which is what #40 settled for
its own two no-op lines: assert the *rule* the pair enforces, not the line.

## 8. Absences

* **`textValueChanged`** (`:788-802`) — the live Count update as a path or filter is
  typed. It relists the directory on every keystroke and the count it maintains is read
  only by the import, so a teammate typing a path and watching `---` stay put is looking
  for this. Named in `show_dialog` since #40.
* **The macro Recorder** (`:454-484`), which is what `defaultBitDepth` exists for.
* **`sortByMetaData`**, reached only by DICOM.
* **`.import.sequence.dir` is written in the session only** (ADR 0011). The divergence is
  smaller than `.zproject.method`'s: this key is written *after* a successful open rather
  than by the dialog, and the guard `arg==null && !isMacro` excludes both scripted doors
  — so only a real click reaches it, which is why the reference run left it untouched.
* **The four other props submenus** `getMenu(path, true)` builds — `File>New`,
  `File>Open Samples`, `File>Save As`, `Image>Adjust`. The mechanism would build them in
  one line each; nothing has measured what Fiji adds.
  **`File>Open Samples` is done** ([#47](https://github.com/aseeber/PyFiji/issues/47)),
  and it cost more than one line: the *shape* had to be measured too, because the
  inventory cannot record a separator. Three remain.
