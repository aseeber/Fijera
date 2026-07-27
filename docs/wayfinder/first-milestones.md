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
- **`+0.5` then integer truncation** is round-half-up, not banker's rounding, and not `numpy.round`.
- **Clamping is one-sided in the loop**: negatives are clamped *before* scaling, overflow *after*.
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

### What PyFiji already has, and what milestone 1 needs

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

**Fiji opens it as a two-slice stack, and the two planes are different images** — plane 1 max 10870, plane 2 max 992 ([Verify the slice's own files open under the surveyed pure-Python readers](https://github.com/aseeber/PyFiji/issues/28), measured in [`slice-readers.md`](slice-readers.md)). So "open a 16-bit image" opens a stack here, and `Image ▸ Type ▸ 8-bit` takes `ImageConverter`'s stack branch. Two consequences milestone 1 has to face rather than discover: the display range it scales by is **plane 1's** (`0..10870`, one range covering both slices), and **`tifffile.imread()` returns plane 1 alone**, silently, because each page carries its own `ImageDescription` shape and tifffile therefore sees two series. Read `pages[]`, or `imread(key=…)`. Whether the milestone keeps this fixture or takes one plane of it is [#29](https://github.com/aseeber/PyFiji/issues/29)'s call.

## Milestone 2 — z-stack max projection

### Click path

1. `File ▸ Import ▸ Image Sequence…` on a folder of z-slices, **or** open a multi-page TIFF stack.
2. `Image ▸ Stacks ▸ Z Project…`
3. Projection type **Max Intensity**, then OK.

Output is a new window titled `MAX_<name>` (`ZProjector.java:610`).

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

### Evidence that max projection is the real habit

- The team's `IJ_Prefs.txt` records **`.zproject.method=1`** — `MAX_METHOD`. Since the code default is `AVG_METHOD`, that value is a deliberate change, not an artifact.
- `Z Project...` has a **hand-bound hotkey, `u`** (`plugin00`), one of only four bound.

### What milestone 2 needs beyond milestone 1

- `Image ▸ Stacks` submenu **contents** — declared in the menu table but empty (`ij1/menus.py:98`); only `Type>` and `Lookup Tables>` have rows so far.
- **The stack half of the data model**, and the image window's slice scrollbar.
- **The first `GenericDialog`** — two numeric fields and one choice. The contract is already documented (a positional queue, not named fields) with ADR 0001's Windows-branch specifics.
- **Image-sequence import**, since the natural input is a folder of single-slice files.
- A second image window, and the `MAX_` title prefix.

### Fixture

`C:\Users\Andrew\Downloads\zstack_Y65p498_bottom_fine_1000exposures-20260714T234213Z-1-001\zstack_Y65p498_bottom_fine_1000exposures\`

| | |
| --- | --- |
| Files | 68 `.pgm` (1,596.9 MB), 1 `.tif`, `run_args.json`, one `.csv` |
| PGM | `P5`, **4302×2862**, `maxval=65535` → 16-bit, 19-byte header, 24,624,648-byte raster |
| Shape | **17 z positions × 4 channel/camera combos** — `green_cam0`, `green_cam1`, `red_cam0`, `red_cam1` |
| Acquisition | `run_args.json`: z 35000→39000 step 250, exposure 1000, `channels=green:0,green:1,red:0,red:1` |

PGM is one of ij1's own formats, which [#5](https://github.com/aseeber/PyFiji/issues/5) found covered entirely by pure Python and [#28](https://github.com/aseeber/PyFiji/issues/28) confirmed against these 68 files: twenty lines of numpy reproduce `PGM_Reader`'s bytes exactly, and 68/68 also match the `mean` and `max` the acquisition tool recorded in `zstack_index.csv`. Three details decide it, in `slice-readers.md` §5: **samples are big-endian** (`PGM_Reader.java:283`) and a little-endian read produces plausible wrong values rather than an error; header comments may appear between any two tokens, so the 19-byte header these files happen to have must not be hard-coded; and ij1 rescales an 8-bit PGM by `maxval` but a 16-bit one not at all.

A sequence import over this folder passes `run_args.json` and `zstack_index.csv` through `FolderOpener`'s filter — neither extension is excluded, and the JSON sorts first — but survives them, because the dimension-establishing loop scans to the first file that opens rather than trusting `list[0]`.

## Provenance, and what this is not

**No Recorder trace was collected.** The instrument in [`workflow-survey.md`](workflow-survey.md) was not used; these two workflows were named directly as typical, and the map's destination asks for one workflow belonging to one teammate rather than a survey of the team.

Every claim above therefore comes from one of:

- **ij1 1.54p source**, cited by file and line
- **`~/.imagej/IJ_Prefs.txt`** — the team's own settings, hotkeys and recent files
- **files measured on disk** — headers read directly, not inferred from names
- **PyFiji's own tree** — what is transcribed versus scaffolding

Two of the survey's five selection criteria were applied and hold: a pure-Python reader exists for the formats, and neither workflow uses a non-stock plugin. The criterion requiring a workflow to span *open → process → measure → save* was **not** applied — neither milestone measures or saves, and that criterion existed to justify a slice as a scope fence, which is the framing this decision withdraws.

An earlier reading of this ticket concluded the team's work is "overwhelmingly batch processing, driven by ij1 macros". That was true of the Script Editor's recent-files list; it is not true of the current project, whose automation is Python and which contains **no ImageJ macros at all**. The 219 `.ijm` files on the machine are a previous lab's archive, dated 2014–2021.
