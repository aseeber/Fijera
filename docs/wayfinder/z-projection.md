# The bytes milestone 2 has to match

What the team's own Fiji does when it imports the 17 `green_cam0` slices as a stack
and projects them, measured rather than reasoned about. From
[#35](https://github.com/aseeber/PyFiji/issues/35).

Regenerate with:

```
"C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple --run tools/zproject_reference.js
python tools/zproject_survey.py --check
```

`tools/zproject_reference.js` needs Fiji once. After that the four TSVs below are
ordinary committed files and `tests/test_zproject_reference.py` diffs against them
anywhere.

| file | what it holds |
| --- | --- |
| [`zproject-reference.tsv`](zproject-reference.tsv) | eight projection cases: title, bit depth, display range, plane digest |
| [`zproject-source.tsv`](zproject-source.tsv) | the 17 source planes' digests, in Fiji's own slice order |
| [`zproject-probes.tsv`](zproject-probes.tsv) | eight coordinates: the 17 inputs and every case's output, checkable by hand |
| [`zproject-quirks.tsv`](zproject-quirks.tsv) | 47 what/input/result facts the findings below rest on |

## The import

`IJ.run("Image Sequence...", "dir=[…] filter=green_cam0 sort")` — the door a menu
click opens, not `FolderOpener.open(path, options)`, which skips the dialog and so
skips the option rewriting and the dialog's own defaults.

It yields **4302×2862×17, 16-bit**, titled `zstack_Y65p498_bottom_fine_1000exposures`
(the folder's name), `nC,nZ,nT = 1,17,1`, not a hyperstack, calibration
`1,1,1,pixel`, display range **244..2966**.

**The filter matches 18 files, not 17.** `green_cam0` also matches
`z35250_green_cam0_l12decon.tif`, which is 2048×2048 where the PGMs are 4302×2862.
The import is 17 slices because `FolderOpener` **skipped** that file, reporting

```
z35250_green_cam0_l12decon.tif: wrong size; 4302x2862 expected, 2048x2048 found
```

which is `IJ.log` at `FolderOpener.java:300` and the only record it happened — the
returned stack simply has one fewer slice. A PyFiji that reached 17 by filtering
harder would match every count here and diverge on the next folder.

**The display range is global, not slice 1's.** `FolderOpener` accumulates
`ip.getMin()`/`ip.getMax()` across every slice (`:364-365`) and calls
`setMinAndMax(min, max)` on the finished stack (`:387`).

**The slice labels are empty.** `FolderOpener` passes each opened image's title as
the label (`:304,368`) and it does not survive to `getSliceLabel`; `Slice_Label` is
null too. So nothing in the imported stack names the file a plane came from. The
order is pinned by digests instead, cross-referenced against
[`slice-reference.tsv`](slice-reference.tsv) from
[#28](https://github.com/aseeber/PyFiji/issues/28) — two references from the same
files, written by different tickets, naming all 17 slices identically with neither
judging the other.

**This folder cannot catch a wrong sort.** Every z value is five digits, so
`StringSorter.sortNumerically` and a plain lexical sort agree. The discriminating
case is four digits against five: `z9000, z10000, z8000` sorts numerically to
`z8000, z9000, z10000` and lexically to `z10000, z8000, z9000`.

**A macro-mode checkbox defaults to off.** `Sort names numerically` is initialised
true and the dialog shows it ticked, but under macro options `gd.getNextBoolean()`
is true only if the key is present — so an options string omitting `sort` imports
with the sort off, silently unlike the dialog.

## The six methods, and which change the output type

For a **16-bit** input:

| case | method | output | title prefix |
| --- | --- | --- | --- |
| `AVG` | Average Intensity | **16-bit** | `AVG_` |
| `MAX` | Max Intensity | 16-bit | `MAX_` |
| `MIN` | Min Intensity | 16-bit | `MIN_` |
| `SUM` | Sum Slices | 32-bit float | `SUM_` |
| `SD` | Standard Deviation | 32-bit float | **`STD_`** |
| `MEDIAN` | Median | **32-bit float** | `MED_` |

Two entries correct what both [#35](https://github.com/aseeber/PyFiji/issues/35)'s
own body and the map said — *"AVG/SUM/SD change the output type (float) where
MAX/MIN/MEDIAN keep it"*:

- **AVG keeps 16-bit.** Every method but Median accumulates into a `FloatProcessor`,
  and `makeOutputImage` (`ZProjector.java:550-575`) converts back to the input type
  for AVG, MAX and MIN alike. Only SUM and SD return the float processor itself
  (`:359-368`).
- **MEDIAN does not keep it.** `doMedianProjection` does `ip2.convertToFloat()` and
  converts back only `if (imp.getBitDepth()==8)`. So Median is the one method whose
  output type depends on the input depth asymmetrically: float from 16-bit, byte
  from 8-bit.

Note also **`STD_`, not `SD_`** — the constant is `SD_METHOD` and the string it
writes is `STD_`.

`makeTitle` ends in `WindowManager.makeUniqueName` (`:616`), so a second projection
by the same method lands on `AVG_<name>-1` rather than replacing the first.

## The rounding rule, and why the milestone cannot test it

`makeOutputImage` writes `(short)(pixels[i]+0.5f)` (`:568`) — round **half up**, then
a truncating cast. `AverageIntensity` accumulates into a **float32** array and
`postProcess` divides by a **float32**.

The mean of **17** integers has a fractional part that is a multiple of 1/17, so it
lands on 8/17 or 9/17 and **never on 0.5**. The reference measured the closest
approach over 8214 sampled pixels: **0.0294**, which is exactly 0.5 − 8/17, and zero
pixels within 0.01. So on the stack this milestone actually projects:

- float32 and float64 accumulation reach **the same bytes**
- round-half-up and round-half-even reach **the same bytes**

Which means the milestone's own case would pass with either rule. That is why the
reference carries two extra cases over **slices 1-2**: an even count puts the mean on
.5 for about half the image. There:

| variant | result |
| --- | --- |
| float32, half-up (ij1's own) | matches |
| float64, half-up | matches |
| float64, `np.round` (half to even) | **3,078,775 pixels wrong** |

So `np.round` is wrong and float64 is safe *on these slice counts* — a measured
licence, not a general one. A stack whose count makes .5 reachable has to be
re-measured.

## What a max projection cannot catch

It is order-independent, so the projected plane is identical however the slices were
ordered. Only the 17 source digests catch a wrong read order, which is why they are
the first thing the reference records and why
`test_pyfijis_pgm_reader_matches_all_seventeen_source_planes_in_order` asserts them
as a sequence. That test passes today: PyFiji's existing `ij1/pgm_reader.py` already
reads all 17 planes byte-identically to Fiji, in order — so a future failure is
isolated to the projection.

`MAX` itself is reachable as a plain elementwise maximum: the float32 round-trip is
exact because every value is an integer below 2²⁴.

## Two hazards for the next session

**Running `Z Project…` writes a preference.** `ZProjector.java:172` calls
`Prefs.set("zproject.method", method)` on every run, so the six-method sweep walks
the in-memory value 0,1,2,3,4,5. The team's committed `.zproject.method=1` survived
byte-for-byte only because the script exits through
`Runtime.getRuntime().halt(0)`, which bypasses `quit()` and therefore
`Prefs.savePreferences()`. Every earlier reference script called `halt(0)` as
hygiene; this is the first where a normal exit would have overwritten a value the
repo has committed. The run *ends* on 1 — the team's own value, because the last
case is Max — which makes the hazard look smaller than it is. The exposure is
mid-run, after Median, where the value is 5.

**Nashorn details that cost a launch each.** A Java array has no JS `clone()` —
use `Arrays.copyOf`. `String.prototype.endsWith` is ES6 and Nashorn is ES5.1.
`FolderOpener.getFilteredList` **nulls entries of the array it is given** (`:668`)
before compacting, so every call needs its own copy. And identifying a new window by
its expected title breaks as soon as a title repeats: the second AVG found the first
one's window and recorded its digest under the new case's key — a wrong reference
that looked right. Diff the open-image ID list instead, and compare the title
afterwards as the measurement it is.
