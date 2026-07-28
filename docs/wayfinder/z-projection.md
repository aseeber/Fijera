# The bytes milestone 2 has to match, and PyFiji matching them

What the team's own Fiji does when it imports the 17 `green_cam0` slices as a stack
and projects them, measured rather than reasoned about. From
[#35](https://github.com/aseeber/PyFiji/issues/35) — and, since
[#39](https://github.com/aseeber/PyFiji/issues/39), what PyFiji's own
`ij1/z_projector.py` does against it. The last section is the second half; everything
above it is the reference and is unchanged by the command being built.

**All eight cases match byte for byte** — six methods over 17 slices plus two over
two — along with every display range, every title including both uniquified ones, and
every bit depth. `tests/test_zproject.py` is the diff and it needs the slice folder;
it skips loudly without it.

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

## What PyFiji does, from #39

`ij1/z_projector.py` transcribes all six methods; `stacks12` is wired through
`ij1/executer.py` and reachable at `Image ▸ Stacks ▸ Z Project...`. Run the diff with:

```
.venv/Scripts/python.exe -m pytest tests/test_zproject.py -q
```

### Three precision regimes inside one command

Not six variations on one loop, which is what a "project in float64 and round"
reimplementation would get wrong:

| method | accumulator | finish |
| --- | --- | --- |
| AVG, SUM | **float32** array (`AverageIntensity`, `:701-735`) | AVG divides by a float32 of the count; SUM does not divide at all |
| MAX, MIN | float32, seeded ∓`Float.MAX_VALUE` (`:739-808`) | nothing |
| SD | two **float64** arrays, `sum` and `sum2` (`:812-867`) | `sqrt(((n·sum2 − sum²)/n)/(n−1))` |
| MEDIAN | the whole stack in float32 (`:618-643`) | sort per pixel; an even count averages the middle pair in float32 |

Then `makeOutputImage` writes `(short)(value + 0.5f)` (`:569`) — a float32 add, a
truncating cast to `int`, and the low 16 bits kept. Round half **up**, and the
narrowing **wraps** rather than clamping.

**A fourth regime exists and raises by name.** `doAverageFloatProjection` (`:655-681`)
accumulates in `double` and skips NaNs, reached only by a 32-bit input's AVG.

`getRayFunction` returns `AverageIntensity` for **both** AVG and SUM (`:535-536`); what
makes them differ is that `doProjection`'s SUM branch never calls `postProcess`. So Sum
Slices is an average that was not divided, and one class really does serve two menu
answers.

### Two of ij1's own conditions here are no-ops, provably

Mutation testing established both, and each is documented where it lives:

- `stdDev>0.0` against `>=0.0` cannot differ. At exactly zero the `else` writes `0f` and
  the `then` would write `sqrt(0/(n−1))`, also `0f`; below zero both take the `else`. The
  guard's job is keeping a negative away from `sqrt`, and the comparison it uses to do
  that is free either way.
- `num>1` against `num>=1` cannot differ. One slice gives `(1·v² − v·v)/1`, and `v·v` is
  exact in float64 for any 16-bit value, so the variance is exactly 0 and the `then`
  branch writes 0 without ever reaching `n−1.0 == 0`.

And one is **unreachable in PyFiji**: `simpleComposite` clearing `isHyperstack`
(`:219-220`) needs `channels==stackSize`, which forces `nZ==nT==1`, which makes
`getNDimensions` 3 and `isHyperStack()` false — so there is nothing left to clear. ij1
reaches it only through `Interpreter.isBatchMode()` at `:217`, and PyFiji has no
interpreter.

### The premise that moved: there is no escape polling

[#39](https://github.com/aseeber/PyFiji/issues/39) inherited *"ADR 0009's thread and
escape polling, since `ZProjector` loops over slices and a 17 × 4302 × 2862 projection is
long enough to want cancelling"*. **`escape` and `abort` appear nowhere in
`ZProjector.java`'s 869 lines.** A Z projection in Fiji cannot be cancelled; it reports
status and progress per slice and runs to the end. Polling would be a divergence dressed
as a transcription, so the absence is the fidelity, and
`test_the_projection_never_polls_the_escape_flag` presses Escape and expects all 17
slices anyway.

Undo moved in the same direction and less far. ADR 0010 expected the command to *say* it
cannot be undone; ij1 calls neither `Undo.setup` nor `Undo.reset`. What empties the slot
is `projImage.show()` reaching `WindowManager.setCurrentWindow`, whose `Undo.reset()`
(`WindowManager.java:48`) is the line — the general rule that undo does not survive
switching windows, not anything this command does. Both directions are asserted, because
a projection run with a non-empty `arg` skips the `show` and leaves the slot alone.

### `ImagePlus.show`, the seam no command had needed

Until this ticket every window on screen was opened by the entry point, so
`ui/main_window.open_image` was reachable from `__main__` and from tests and from nowhere
else. `Z Project...` makes a *new* image and has to display it, and ij1 does that in
`ImagePlus.show` (`:486-537`) — so the seam went there, over a `show_listener` that `ui/`
installs, marshalled by an **emit-and-wait** on a `threading.Event`.

That is the dialog seam's mechanism for the dialog seam's reason, and one emit serves both
of ADR 0009's entry points because the Marshal's connections are `AutoConnection`: a
same-thread emit is delivered directly, so `executer.run` has its window before `show()`
returns; a cross-thread emit is queued, so a worker blocks while the GUI thread builds it.
It **waits** rather than firing and forgetting because ij1's `show()` is synchronous —
`ImageWindow`'s constructor reaches `WindowManager.addWindow`, so the new image is current
on the next line and `makeUniqueName` already counts it, and `ZProjector` calls
`imp.unlock()` on the line after showing.

The window class is still chosen in `open_image`, where #38 put it, because that branch
needs the two Qt classes and `ij1/` naming them would be the wrong direction. What
`ImagePlus.show` owns is *that a window is opened at all*, and the `:493` guard in front
of it.

`test_a_projection_driven_through_the_menu_opens_a_second_window` drives both backwards
seams nested inside one command, on the click path.

### The preference: the first key any command writes

`.zproject.method` is the first **dotted** key in `ij1/prefs.py`'s registry, so it is also
the first to exercise the namespace split that module's docstring describes:
`Prefs.get(key,double)` reads `ijPrefs` under `"."+key` and cannot see `IJ_Props.txt` at
all. The team's value is **1**, so their dialog opens on Max where a PyFiji reading
nothing would offer Average.

It is read per projection (`ZProjector.java:27` is an *instance* field initialiser, hence
`prefs.CALL_SITE`) and **written on every run** (`:174`). DECLARED DIVERGENCE: PyFiji's
`prefs.set` is session-scoped because ADR 0011 rules writing out, so PyFiji never commits
a method over the team's own value where their Fiji does on quit. The safe direction, and
still a difference — and it is what made `halt(0)` load-bearing rather than hygiene while
#35 measured the six methods.

### The 27 menu rows, built by the mechanism rather than listed

`ij1/menus.py` now carries `IJ_Props.txt`'s `stacks01`-`stacks17` verbatim and transcribes
`addSubMenu`'s prefix derivation, loop and per-row parse, so that submenu's rows are the
file's. It is the first place the *prefix* is derived instead of written down, and the
measurement validates the parser rather than the other way round: of the three rows with
bracket grammar, only `Orthogonal Views[H]` loses its bracket and gains `Ctrl+Shift+H`
while `[>]` and `[/]` keep theirs, and `addPluginItem`'s rule produces exactly that with
no special case.

**The trailing underscore is load-bearing.** `Image ▸ Stacks ▸ Tools_` lowercases to
`tools_` and reads `tools_01`-`tools_12`; `Analyze ▸ Tools` is named `Tools` and reads
`tools01`-`tools09`. Two different submenus off one apparent prefix, and stripping the
underscore would put nine analysis rows inside `Image ▸ Stacks`. The displayed name is
`name.replace('_', ' ')`, so `Animation_` shows as `Animation ` **with a trailing space** —
exactly the load-bearing trailing space `ij1/menus.py`'s docstring warns about, arriving
from the mechanism rather than from a typo.

The other 26 rows answer a click. The sixteen `IJ_Props.txt` rows nothing backs refuse **by
name**, taking the ij1 class from the props row itself — *"Not built yet: Add Slice"* in
the status bar with `ij.plugin.StackEditor("add")` in the log — which needs no module per
class and nothing hand-copied. Fiji's own eight rows stay silent, because nothing in ij1
names their classes and inventing one would be worse; they render, because ADR 0005 makes
Fiji's window the target and 27 is the number on screen.

### Three bugs the first real caller found

All three are CONTEXT.md's twenty-second caution — a code path only the tests had ever
driven:

- **`GenericDialog.layout` had no measurer in production.** Every dialog for a whole ticket
  was built by a test that passed its own; `ZProjector` is the first command to construct
  one, so a real click raised `ValueError` from inside `pack()`. Fixed with a module-level
  `measurer` factory that `ui/generic_dialog.install` sets.
- **`Edit ▸ Undo` had been dead since ADR 0010.** `_build_menus` wired only its submenu
  branch, and `Undo` is the one registered command sitting directly under a top-level menu.
  Fixed by the recursive `_fill` that `Image ▸ Stacks`'s nested submenus needed anyway.
- **`IJ.show_progress_index(0, 0)` divided by zero.** `ProgressBar.java:123-124` guards
  `finalIndex == 0` and reports **-1**, which erases the bar; PyFiji had no guard because
  no caller had ever passed a zero final index. `Z Project...` does, for a one-slice range
  — a user typing the same number into both fields.

### What #40 moved here

The `All time frames` checkbox is **built and read** as of
[#40](https://github.com/aseeber/PyFiji/issues/40), which built `GenericDialog.addCheckbox`
for `FolderOpener`'s dialog. Two consequences for this command.

`run2` now reads it where ij1 reads it (`:175-176`), under the same condition the dialog
built it under — `nFrames>1 && nSlices>1` — so the positional queues stay aligned and a
frame-less hyperstack reads nothing rather than reading an absent field. It is the first
time any PyFiji *command* reads a checkbox at all.

And the raise moved: what the hyperstack branch is missing is now only
`doHyperStackProjection` (`:414-464`), so it sits at the top of `do_projection` where ij1
dispatches (`:383-384`) rather than in `run2`. **The two shapes #39 distinguished have
collapsed into one.** A 2c x 3z x 2t stack used to stop at `add_checkbox` before the lock,
and a 2c x 3z x 1t one got as far as the projection; both now build their dialog, read what
they have, and stop at the arithmetic. Worth recording because #39's own findings said the
checkbox was *"the single line that unblocks the most"* — it was, and this is what it
unblocked.

### What this still does not prove

The **projected pixels** are Fiji's, byte for byte, on all eight cases. The **drawn
window** is not asserted: the canvas has no reference pixel of either kind, which is
carried unchanged from map #1 and is the one method surface both maps have closed without.
So this says the projection is computed correctly and displayed at all, not that it is
displayed correctly.

And the **import** arrived with #41. `tests/test_zproject.py`'s `imported` fixture still
stands in for `FolderOpener` with exactly the facts #35 measured — 4302×2862×17, 16-bit,
the folder's name, `1,17,1`, display range 244..2966 — and it stays that way on purpose:
the projection is what those tests are about, and a fixture that reads 400 MB off disk to
prove it would be asserting the importer twice. What changed is that the *real* importer
now produces those same facts and is asserted against the same digests in
`tests/test_import_sequence.py`, so the fixture is a shortcut rather than a stand-in for
something absent. See [`import-sequence.md`](import-sequence.md), and note the one thing
it moved here: #35's blank slice labels turn out to be **PGM's** doing rather than
`FolderOpener`'s, so a folder of TIFFs would give the projection's source stack real
labels and a different window subtitle.
