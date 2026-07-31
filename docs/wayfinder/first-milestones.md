# The first milestones

What PyFiji reproduces first, and in what order. Decided in [Enumerate the team's Fiji workflows and choose the first slice](https://github.com/aseeber/PyFiji/issues/2).

Source citations are against the pinned **ij1 1.54p** tree, matching ADR 0005. Where this doc disagrees with a running Fiji, Fiji wins — correct it here.

## Staging, not fencing

**The goal is all of Fiji's functionality.** A milestone is the next thing made to run, not a boundary around what counts. Nothing is out of scope merely because a milestone doesn't touch it — the map's *Out of scope* section lists only work ruled out on its own evidence.

This replaces the earlier framing, in which the first slice fixed the scope of the whole map and everything it didn't touch was out of scope by construction. That framing is withdrawn.

| | Milestone | Why here |
| --- | --- | --- |
| 1 | Open a 16-bit image, `Image ▸ Type ▸ 8-bit` | Lands entirely on transcribed, pixel-asserted ground. No dialog. Exact arithmetic. Needs the least from the data model. |
| 2 | Open a z-stack, `Image ▸ Stacks ▸ Z Project…` → Max Intensity | Forces the stack model, the first `GenericDialog`, and sequence import together. |

Milestones past 2 are deliberately not enumerated here — see the map's *Not yet specified*.

## Milestone 1 — 16-bit → 8-bit

### Click path

1. `File ▸ Open…` a 16-bit grayscale image.
2. `Image ▸ Type ▸ 8-bit`.

Two commands. No dialog is shown at any point: `Image ▸ Type`'s rows are direct commands.

### What ij1 does

`Converter` implements every row of the Type submenu (`Converter.java:7`), dispatching on the **menu label as a string** — `"8-bit"`, `"16-bit"`, `"32-bit"`, `"8-bit Color"`, `"RGB Color"`, `"RGB Stack"`, `"HSB Stack"`, `"Lab Stack"`, `"HSB (32-bit)"` (`Converter.java:38-41`). The label *is* the argument, which is the same labels-as-primary-keys pattern the menu table already relies on.

Around the conversion, `Converter.run` does five things worth reproducing (`Converter.java:14-36`, `41-55`):

- locks the image, and logs `<<Converter: image is locked>>` if it can't
- calls `imp.setTitle(imp.getTitle())` afterwards **purely to refresh the Window menu's size column**
- deletes the ROI, and resets the threshold if one is set
- sets `imp.changes = true` (so closing prompts to save)
- shows `Converting to 8-bit...` in the status bar

**Which class does the work depends on the stack size, and the fixture is a stack.** `Converter.convert` splits at `Converter.java:44-45`, and `ImageConverter.convertToGray8` *returns* at `:25-28` before its own body runs:

```java
if (imp.getStackSize()>1) {
    new StackConverter(imp).convertToGray8();
    return;
}
```

So a click on the fixture reaches `StackConverter.convertToGray8`, which reads the display range **once** from the current slice and applies it to every slice (`StackConverter.java:55-56, 70`). One thing turns on the `return`: the `Prefs.useInvertingLut` postlude below is after it, so **converting a stack does not apply the inverting LUT and converting a single image does**. An earlier version of this section described the fixture as taking "`ImageConverter`'s stack branch", which reads as though the body ran; corrected in [#29](https://github.com/aseeber/PyFiji/issues/29).

For a single 16-bit image, `ImageConverter.convertToGray8` (`ImageConverter.java:24-55`) reaches `ip.convertToByte(doScaling)` at line 36, which lands in `TypeConverter.convertShortToByte` (`TypeConverter.java:49-73`):

```java
int value, min=(int)ip.getMin(), max=(int)ip.getMax();
double scale = 256.0/(max-min+1);
for (int i=0; i<size; i++) {
    value = (pixels16[i]&0xffff)-min;
    if (value<0) value = 0;
    value = (int)(value*scale+0.5);
    if (value>255) value = 255;
    pixels8[i] = (byte)value;
}
```

Four details that are easy to get wrong and each change pixels:

- **The divisor is `256.0/(max-min+1)`, not `255.0/(max-min)`.** Off-by-one here shifts every value.
- **`min`/`max` are the display range, not the data range.** `ShortProcessor.getMin`/`getMax` (`ShortProcessor.java:248,254`) return the values `setMinAndMax` stored, falling back to `findMinAndMax` only when unset. So **the result of a 16→8-bit conversion depends on where Brightness/Contrast was left.** This is the single most consequential fact about milestone 1.
- **`+0.5` then integer truncation** is round-half-up, not banker's rounding, and not `numpy.round`. And it is not the only rounding on the path: `setMinAndMax` has *already* applied `Math.round` to the display range on the way in (`:272-273`), so a range of 10.4..200.6 arrives here as 10..201 and not 10..200. Meanwhile `IJ.d2s` rounds **half-even**, because its `DecimalFormat` is built with no `setRoundingMode` (`IJ.java:113-117`) — two roundings in one codebase, going opposite ways.
- **Clamping is one-sided in the loop**: negatives are clamped *before* scaling, overflow *after*. Measured in [#29](https://github.com/aseeber/PyFiji/issues/29): collapsing the two into a single `clip(0, 255)` changes **nothing** for any range a user would normally set, and changes 4000 of 4001 pixels once `max < min` makes the scale negative — which `ShortProcessor.setMinAndMax` permits where `ByteProcessor`'s returns early (`ByteProcessor.java:434-435`).
- The scaling branch keeps `ip.getCurrentColorModel()`; the non-scaling branch keeps `ip.getColorModel()` (`TypeConverter.java:63,71`). Not the same call.

Then `Prefs.useInvertingLut` can invert the LUT and the pixels afterwards (`ImageConverter.java:51-54`).

### Both Conversions options are session-scoped in 1.54p

`Edit ▸ Options ▸ Conversions…` offers *Scale when converting* and *Weighted RGB conversions*, plus a calibrate setting. **Neither conversion flag is persisted in 1.54p, and both were disabled by commenting out the code rather than removing it:**

| Setting | Load | Save |
| --- | --- | --- |
| `doScaling` | `ImageConverter.java:14` — Prefs-backed initialiser **commented out**; line 15 hard-codes `true` | never written |
| `calibrateConversions` | `Prefs.java:600` — **commented out** | `Prefs.java:633` — **commented out** |

`Prefs.java:62` still defines `CALIBRATE_CONVERSIONS=1<<14`; the bit is dead. For contrast, `useInvertingLut` sitting beside it loads at `Prefs.java:567` and saves at `Prefs.java:609` normally — so this is not "options don't persist", it is these two specifically.

**Consequence for PyFiji:** a `scale.conversions` key read out of `IJ_Prefs.txt` would be reproducing a preference ij1 does not have. `doScaling` starts `true` every launch and only a mid-session visit to the Conversions dialog changes it. This is why the key is absent from the team's own prefs file.

### Milestone 1 is done

**Built and asserted against Fiji's own bytes** — [#29](https://github.com/aseeber/PyFiji/issues/29), findings in [`eight-bit-conversion.md`](eight-bit-conversion.md). `python -m pyfiji --open <file>.tif` then `Image ▸ Type ▸ 8-bit` produces 23 of 23 plane digests identical to the team's Fiji, across both `Converter` branches and five display-range setups. The command layer's shape is [ADR 0008](../adr/0008-command-layer.md).

Two things the checklist below asked for are deliberately **not** done, and both are recorded rather than quietly dropped: `Undo` (so a converted image is undoable in Fiji and is not in PyFiji), and the slice scrollbar's *fidelity* — a scrollbar exists so that a two-slice file is not presented as one image, but `ij.gui.StackWindow`'s geometry is unmeasured and belongs to milestone 2 below. **Both are now done**: `Undo` by [#33](https://github.com/aseeber/PyFiji/issues/33), and the scrollbar by [#36](https://github.com/aseeber/PyFiji/issues/36) and [#38](https://github.com/aseeber/PyFiji/issues/38) — measured at 22 px, then replaced with a real `StackWindow` subclass carrying the icon and the band as a sum.

The original checklist follows, since it is what the milestone was scoped against.

Already built and asserted against Fiji's own pixels:

- `Image ▸ Type` in the menu table with `8-bit` as its **first row**, and the separator at `Menus.java:164` (`ij1/menus.py:132`)
- the drop-down's geometry, placement, clamping, separators and check glyph — ADR 0006 and the closed menu tickets
- the display-range formulas and autoscale, in `ij1/` transcription
- `ij1/short_processor.py`, `ij1/contrast_adjuster.py`

Still needed:

- **`ImagePlus` as a data model.** `ij1/image_plus.py` is window-title formatting only; the model is [Decide how images, stacks, calibration, and ROIs are represented](https://github.com/aseeber/PyFiji/issues/6). Milestone 1 needs the *minimum* of it: one 2D image, a bit depth, a display range, a LUT.
- **A reader for the opened file.** The cross-check is done: [`slice-readers.md`](slice-readers.md) measured every file in the folder against Fiji's own planes, and both `tifffile` (per page) and Pillow recover this TIFF byte-for-byte. What is left is writing PyFiji's, and choosing which package it leans on ([#31](https://github.com/aseeber/PyFiji/issues/31)).
- **`ij1/type_converter.py`** transcribing the arithmetic above.
- **The command layer's first member** — something that plays `Converter`'s part, including the lock, the title refresh and the status message.
- **A ByteProcessor** and the type/LUT change reflected in the window's subtitle.

### Fixture

`z35250_green_cam0_l12decon.tif` from the z-stack folder below: 2048×2048, 16-bit, uncompressed, `photometric=1`, 2 IFDs. Any of the `.pgm` files serve as a larger case.

**Fiji opens it as a two-slice stack, and the two planes are different images** — plane 1 max 10870, plane 2 max 992 ([Verify the slice's own files open under the surveyed pure-Python readers](https://github.com/aseeber/PyFiji/issues/28), measured in [`slice-readers.md`](slice-readers.md)). So "open a 16-bit image" opens a stack here, and `Image ▸ Type ▸ 8-bit` takes `StackConverter` (see above — *not* `ImageConverter`'s body, as an earlier version of this file said). Two consequences milestone 1 has to face rather than discover: the display range it scales by is **plane 1's** (`0..10870`, one range covering both slices), and **`tifffile.imread()` returns plane 1 alone**, silently, because each page carries its own `ImageDescription` shape and tifffile therefore sees two series. Read `pages[]`, or `imread(key=…)`.

[#29](https://github.com/aseeber/PyFiji/issues/29) **kept the fixture as it opens** and built both of `Converter`'s branches rather than narrowing the milestone to one plane. It also established *why* the range is plane 1's, which is less obvious than it looks: the rule is `Opener.openTiffStack`'s slice-1 autoscale (`Opener.java:905-911`), and `FileOpener.openStack` has a **different** rule for contiguous stacks that falls back to the whole stack's extent (`FileOpener.java:301-303`). This fixture cannot tell the two apart, because its plane 1 holds both the global minimum and the global maximum — so three synthetic specimens settle it. See [`eight-bit-conversion.md`](eight-bit-conversion.md).

## Milestone 2 — z-stack max projection

### Click path

1. `File ▸ Import ▸ Image Sequence…` on a folder of z-slices, **or** open a multi-page TIFF stack.
2. `Image ▸ Stacks ▸ Z Project…`
3. Projection type **Max Intensity**, then OK.

Output is a new window titled `MAX_<name>` (`makeTitle`, `ZProjector.java:606-616` — the
prefix switch is `:608-614` and `:615` is the `WindowManager.makeUniqueName` the earlier
`:610` citation landed inside).

**Step 2 runs, since [#39](https://github.com/aseeber/PyFiji/issues/39)** — all six
methods, byte-identical to Fiji on the team's own 17 slices, opening a second window
through `ImagePlus.show`. **And step 1 runs, since
[#41](https://github.com/aseeber/PyFiji/issues/41)**: `File ▸ Import ▸ Image Sequence…`
opens the folder as the same 17-slice stack, verified against #35's per-plane digests, so
the two halves of the milestone now meet without a fixture standing between them. What
the import still refuses is four of the dialog's own answers — `Use virtual stack`,
`Open as separate images`, `Scale` below 100 and `Type:` other than `default` — each by
name, and none of them on the workflow's path. See
[`import-sequence.md`](import-sequence.md).

### What ij1 does

`ZProjector` (`ZProjector.java:18-27`):

```java
public static final int AVG_METHOD = 0;
public static final int MAX_METHOD = 1;
public static final int MIN_METHOD = 2;
public static final int SUM_METHOD = 3;
public static final int SD_METHOD = 4;
public static final int MEDIAN_METHOD = 5;
private static final String METHOD_KEY = "zproject.method";
private int method = (int)Prefs.get(METHOD_KEY, AVG_METHOD);
```

The dialog is three fields in this order (`ZProjector.java:293-298`):

```java
GenericDialog gd = new GenericDialog("ZProjection");
gd.addNumericField("Start slice:",startSlice,0);
gd.addNumericField("Stop slice:",stopSlice,0);
gd.addChoice("Projection type", METHODS, METHODS[method]);
```

Note that unlike the Conversions flags, `zproject.method` **is** persisted — `Prefs.get`/`Prefs.set` on a live key. The default is `AVG_METHOD`.

Two things about that key which #39 established and this section had no way to know. It is
read at a **call site** rather than at class load, because `private int method` is an
*instance* field initialiser — so a second projection in one session opens on the first
one's answer. And PyFiji's write is session-scoped, since ADR 0011 rules out writing the
file, which is a declared divergence rather than an omission: their Fiji commits the method
on quit and PyFiji never does. See [`z-projection.md`](z-projection.md).

The three fields above are also what #37 measured against Fiji's own dialog and what #39
now builds; the `All time frames` checkbox `:298-299` adds for a hyperstack is not built,
and that raise is reachable — the fixture folder imported whole is 17 z × 4 channels.

### Evidence that max projection is the real habit

- The team's `IJ_Prefs.txt` records **`.zproject.method=1`** — `MAX_METHOD`. Since the code default is `AVG_METHOD`, that value is a deliberate change, not an artifact.
- `Z Project...` has a **hand-bound hotkey, `u`** (`plugin00`), one of only four bound.

### What milestone 2 needs beyond milestone 1

- ~~`Image ▸ Stacks` submenu **contents** — declared in the menu table but empty; only `Type>` and `Lookup Tables>` have rows so far.~~ **There is no menu table.** [#39](https://github.com/aseeber/PyFiji/issues/39) filled this submenu from `IJ_Props.txt` and [#68](https://github.com/aseeber/PyFiji/issues/68) ported `Menus.addMenuBar` outright, so every submenu the vendored file describes has its rows — 418 leaves of Fiji's 1065, with the remainder named as four seams rather than as blanks.
- ~~**The stack half of the data model**, and the image window's slice scrollbar.~~
  **Both halves done.** The model existed already (milestone 1 built `PlaneSource`,
  `n_slices` and the position↔index arithmetic), and
  [#38](https://github.com/aseeber/PyFiji/issues/38) replaced the scaffolding
  scrollbar with a real `StackWindow` subclass measured against Fiji's chrome.
- ~~**The first `GenericDialog`** — two numeric fields and one choice. The contract is
  already documented (a positional queue, not named fields) with ADR 0001's
  Windows-branch specifics.~~ **Built by
  [#37](https://github.com/aseeber/PyFiji/issues/37)**, and the contract was the easy
  half. What the documentation did not have was the *appearance*: the AWT peers'
  preferred sizes are Windows' arithmetic with no ij1 source to cite, so
  `tools/awt_dialog_peers.js` measures them and
  [`generic-dialog.md`](generic-dialog.md) holds the five rules that reproduce Fiji's
  ZProjection dialog on all nine components. It also closed ADR 0009's last open
  question — a modal dialog from a command thread — which needed no new mechanism.
- **Image-sequence import**, since the natural input is a folder of single-slice files.
- A second image window, and the `MAX_` title prefix.

### Fixture

`<fixture>\zstack_Y65p498_bottom_fine_1000exposures-20260714T234213Z-1-001\zstack_Y65p498_bottom_fine_1000exposures\`

`<fixture>` is whatever `PYFIJI_FIXTURE_DIR` or a gitignored `fixture.local` names on a
machine that has the folder — see [`tools/fixture.py`](../../tools/fixture.py). It is a
private specimen folder: not committed, and its location is not a property of the repo,
so nothing tracked writes it down. Everything that needs it skips and says so when it is
absent.

| | |
| --- | --- |
| Files | 68 `.pgm` (1,596.9 MB), 1 `.tif`, `run_args.json`, one `.csv` |
| PGM | `P5`, **4302×2862**, `maxval=65535` → 16-bit, 19-byte header, 24,624,648-byte raster |
| Shape | **17 z positions × 4 channel/camera combos** — `green_cam0`, `green_cam1`, `red_cam0`, `red_cam1` |
| Acquisition | `run_args.json`: z 35000→39000 step 250, exposure 1000, `channels=green:0,green:1,red:0,red:1` |

PGM is one of ij1's own formats, which [#5](https://github.com/aseeber/PyFiji/issues/5) found covered entirely by pure Python and [#28](https://github.com/aseeber/PyFiji/issues/28) confirmed against these 68 files: twenty lines of numpy reproduce `PGM_Reader`'s bytes exactly, and 68/68 also match the `mean` and `max` the acquisition tool recorded in `zstack_index.csv`. Three details decide it, in `slice-readers.md` §5: **samples are big-endian** (`PGM_Reader.java:283`) and a little-endian read produces plausible wrong values rather than an error; header comments may appear between any two tokens, so the 19-byte header these files happen to have must not be hard-coded; and ij1 rescales an 8-bit PGM by `maxval` but a 16-bit one not at all.

A sequence import over this folder passes `run_args.json` and `zstack_index.csv` through `FolderOpener`'s filter — neither extension is excluded, and the JSON sorts first — but survives them, because the dimension-establishing loop scans to the first file that opens rather than trusting `list[0]`.

Measured since, in [#35](https://github.com/aseeber/PyFiji/issues/35): with the milestone's own **`filter=green_cam0`** those two sidecars never reach that loop — the filter drops them — and a different file becomes the hazard. `green_cam0` matches **18** names, not 17, because it also matches `z35250_green_cam0_l12decon.tif`, and the import is 17 slices because `FolderOpener` **skips** that file for being 2048×2048 where the PGMs are 4302×2862, logging `wrong size; 4302x2862 expected, 2048x2048 found` (`FolderOpener.java:300`). See [`z-projection.md`](z-projection.md).

## Provenance, and what this is not

**No Recorder trace was collected.** The instrument in [`workflow-survey.md`](workflow-survey.md) was not used; these two workflows were named directly as typical, and the map's destination asks for one workflow belonging to one teammate rather than a survey of the team.

Every claim above therefore comes from one of:

- **ij1 1.54p source**, cited by file and line
- **`~/.imagej/IJ_Prefs.txt`** — the team's own settings, hotkeys and recent files
- **files measured on disk** — headers read directly, not inferred from names
- **PyFiji's own tree** — what is transcribed versus scaffolding

Two of the survey's five selection criteria were applied and hold: a pure-Python reader exists for the formats, and neither workflow uses a non-stock plugin. The criterion requiring a workflow to span *open → process → measure → save* was **not** applied — neither milestone measures or saves, and that criterion existed to justify a slice as a scope fence, which is the framing this decision withdraws.

An earlier reading of this ticket concluded the team's work is "overwhelmingly batch processing, driven by ij1 macros". That was true of the Script Editor's recent-files list; it is not true of the current project, whose automation is Python and which contains **no ImageJ macros at all**. The 219 `.ijm` files on the machine are a previous lab's archive, dated 2014–2021.
