# PyFiji Real-World ImageJ (`.ijm`) Macro Corpus & Benchmarks

`benchmarks/macro_corpus.py` exercises **25 realistic community bioimaging macros** written in
ImageJ's macro language (`.ijm`) against deterministically generated synthetic microscopy images
in temporary directories (no binary fixtures committed, no GUI windows opened, isolated prefs).

## Coverage (8 Bioimaging Categories, 25 Macros)

1. **Nuclei & Cell Counting (01–04):** `Subtract Background...`, `Gaussian Blur...`,
   `setAutoThreshold` (`Otsu`, `Triangle`, `Huang`), `Convert to Mask`, `Fill Holes`, `Watershed`,
   `Set Measurements...`, `Analyze Particles...`, `Find Maxima...`, `nResults` & `getResult`.
2. **Multi-Channel & Ratio (05–07):** `Split Channels`, `Measure`, 32-bit `Image Calculator...`
   FRET acceptor/donor division, LUTs (`Green`, `Magenta`), `Merge Channels...`, `Stack to RGB`.
3. **Z-Stack & Profiling (08–10):** `Z Project...` (`Max Intensity`, `Average Intensity`,
   `Sum Slices`), `nSlices` / `setSlice` / `getStatistics` focus-sweep profiling,
   `Make Substack...`, `Make Montage...`.
4. **ROI Manager Batch (11–13):** `roiManager("Reset")`, `roiManager("Add")`, `roiManager("Count")`,
   `roiManager("Select", i)`, `roiManager("Measure")`, `roiManager("Save", ...)` zip export,
   particle-to-channel ROI transfer (`Analyze Particles... add`).
5. **Batch Folder Processing (14–16):** `setBatchMode(true)`, `getFileList`, `endsWith`, `open`,
   `File.makeDirectory`, `File.exists`, `saveAs("Tiff", ...)`, `saveAs("Results", ...)`,
   `saveAs("PNG", ...)`, `Table.create` / `Table.set` / `Table.save`.
6. **Calibration & Figure Prep (17–19):** `Properties...`, `Set Scale...`, `getPixelSize`,
   `Fire` LUT, `RGB Color`, `Scale Bar...`, `Overlay.addSelection`, `Overlay.size`, `Flatten`,
   `saveAs("PNG", ...)`.
7. **Morphology & Filtering (20–22):** `Open`, `Close-`, `Dilate`, `Erode`, `Median...`,
   `Unsharp Mask...`, `Find Edges`, `Duplicate...`, `Crop`, `Flip Vertically`,
   `Rotate 90 Degrees Left`, `Rotate... `, `Scale...`.
8. **Macro Language Idioms (23–25):** `Array.sort`, `Array.getStatistics`, `Array.slice`,
   `Array.concat`, `Array.reverse`, `Array.getSequence`, `split`, `replace`, `substring`,
   `String.pad`, `String.join`, `File.saveString`, `File.length`, `File.getDirectory`,
   user-defined functions & recursion, `getPixel`, `Table.create` / `Table.set` / `Table.get`.

## Reproducing

Run the full 25-macro PyFiji benchmark (PowerShell, from the repo/worktree root):

```powershell
$env:PYTHONPATH = "$(Get-Location)\src"
& F:\PyFiji\.venv\Scripts\python.exe benchmarks/macro_corpus.py
```

Run with matched headless ImageJ 1.54p (`jjs -J-Djava.awt.headless=true` against
`C:\Utility\Fiji.app\jars\ij-1.54p.jar`) numeric parity & timing comparison:

```powershell
$env:PYTHONPATH = "$(Get-Location)\src"
& F:\PyFiji\.venv\Scripts\python.exe benchmarks/macro_corpus.py --compare-fiji
```

Run the fast CI pytest suite (no `jjs`, no tracemalloc second pass, completes in ~2–3 s):

```powershell
$env:PYTHONPATH = "$(Get-Location)\src"
& F:\PyFiji\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_macro_corpus.py
```

## Measured Results (2026-11-23, Windows 11, Python 3.10 + NumPy/Pillow/tifffile)

Wall-clock time is measured in pass 1 without `tracemalloc` overhead; peak Python heap memory
(`tracemalloc.get_traced_memory()[1]`) is measured in an isolated second pass.

| # | Macro | Category | Status | Wall (ms) | Peak RAM (KB) | Summary |
| --- | --- | --- | --- | ---: | ---: | --- |
| 01 | `01_nuclei_watershed_count` | Nuclei & Cell Counting | PASS | 371.0 | 1366.4 | count=15, mean_area=240.1, mean_circ=0.896 |
| 02 | `02_spot_counting_find_maxima` | Nuclei & Cell Counting | PASS | 163.9 | 817.0 | spots=12, sbr=8.37 |
| 03 | `03_cell_morphometry_filter` | Nuclei & Cell Counting | PASS | 52.0 | 381.5 | count=5, round=5, feret=23.20, perim=72.67 |
| 04 | `04_threshold_methods_compare` | Nuclei & Cell Counting | PASS | 73.0 | 268.3 | methods=3, otsu=11.3%, tri=30.4%, huang=21.3% |
| 05 | `05_rgb_split_channel_means` | Multi-Channel & Ratio | PASS | 10.0 | 260.9 | R=37.62, G=41.82, B=14.95, R/G=0.900 |
| 06 | `06_fret_ratiometric_calc` | Multi-Channel & Ratio | PASS | 15.0 | 235.5 | center=1.7000, ratio_mean=1.610, ratio_max=1.700 |
| 07 | `07_multichannel_merge_composite` | Multi-Channel & Ratio | PASS | 146.7 | 588.5 | channels=2, composite=1, rgb_ch=1, saved=1 |
| 08 | `08_zstack_projections` | Z-Stack & Profiling | PASS | 136.6 | 684.7 | max=2723.8, avg=835.6, sum/avg=7.999 |
| 09 | `09_zstack_focus_profile` | Z-Stack & Profiling | PASS | 13.3 | 159.9 | best_slice=6/10, best_std=16.67, z_mean=22.05 |
| 10 | `10_substack_montage_summary` | Z-Stack & Profiling | PASS | 19.6 | 232.0 | sub_z=6, montage=192x128, saved=1 |
| 11 | `11_roimanager_grid_measure` | ROI Manager Batch | PASS | 17.5 | 82.0 | rois=9, rows=9, tile_mean=[46.2..196.2], after_reset=0 |
| 12 | `12_roimanager_particle_extract` | ROI Manager Batch | PASS | 27.8 | 150.5 | total=4, positive=2 |
| 13 | `13_roimanager_bg_subtract_roi` | ROI Manager Batch | PASS | 12.8 | 379.6 | bg=30.0, corr_avg=143.3, zip=1 |
| 14 | `14_batch_folder_segment_export` | Batch Folder Processing | PASS | 189.4 | 591.4 | processed=3, particles=25, masks=3, csvs=3 |
| 15 | `15_batch_qc_summary_table` | Batch Folder Processing | PASS | 34.6 | 105.9 | rows=4, avg_mean=64.72, csv=1 |
| 16 | `16_batch_crop_normalize_convert` | Batch Folder Processing | PASS | 470.6 | 376.8 | exported=3, all_exist=1, size=64x64 |
| 17 | `17_calibration_scalebar_figure` | Calibration & Figure Prep | PASS | 140.8 | 1209.6 | pw=0.25 µm, png=1, bar_changed=1 |
| 18 | `18_calibrated_particle_sizing` | Calibration & Figure Prep | PASS | 21.2 | 201.7 | count=2, area=49.81 um^2 (expected ~50.27) |
| 19 | `19_overlay_annotations_flatten` | Calibration & Figure Prep | PASS | 22.1 | 499.2 | overlay_size=3, flat=120x120, png=1 |
| 20 | `20_morphology_open_close_clean` | Morphology & Filtering | PASS | 24.5 | 501.1 | fg_raw=1919, fg_clean=1897, fg_final=1897 |
| 21 | `21_edge_enhance_unsharp_pipeline` | Morphology & Filtering | PASS | 80.3 | 1530.5 | med_std=51.61, usm_std=54.74, edge_mean=51.92 |
| 22 | `22_geometric_crop_rotate_flip` | Morphology & Filtering | PASS | 11.0 | 477.8 | crop=64x48, scaled=24x32, rot_mean=58.71 |
| 23 | `23_array_stats_sort_rank` | Macro Language Idioms | PASS | 2.5 | 40.8 | min=10, max=500, mean=101.25, trimmed=50.00 |
| 24 | `24_string_parsing_filename_metadata` | Macro Language Idioms | PASS | 4.7 | 81.0 | canonical='EXP04-B03-C02-Z007-T012', bytes=24, dir_parent='/exp/' |
| 25 | `25_recursion_functions_and_tables` | Macro Language Idioms | PASS | 13.3 | 84.5 | fact7=5040, gcd=6, diag_sum=360, table_size=10 |

- **Pass rate:** **25 / 25 (100%)**
- **Cumulative PyFiji runtime (all 25 macros):** **2,074.1 ms** (~2.1 s total, median 22.1 ms/macro)
- **Max per-macro peak `tracemalloc`:** **1,530.5 KB** (~1.5 MB)

## Headless ImageJ 1.54p (`ij-1.54p.jar`) Parity & Runtime Comparison

Comparing against vanilla `C:\Utility\Fiji.app\jars\ij-1.54p.jar` invoked via bundled Zulu JDK 8
`jjs.exe -J-Djava.awt.headless=true` (with `Menus.pluginsTable` seeded via reflection from
`IJ_Props.txt` + core built-in commands):

| Macro | PyFiji (ms) | IJ1 in-JVM (ms) | Parity | Details |
| --- | ---: | ---: | --- | --- |
| `04_threshold_methods_compare` | 73.0 | 76.7 | MATCH | exact parity (4/4 metrics) |
| `09_zstack_focus_profile` | 13.3 | 14.2 | MATCH | exact parity (4/4 metrics) |
| `19_overlay_annotations_flatten` | 22.1 | 115.4 | MATCH | exact parity (4/4 metrics) |
| `20_morphology_open_close_clean` | 24.5 | 15.3 | MATCH | exact parity (3/3 metrics) |
| `23_array_stats_sort_rank` | 2.5 | 0.9 | MATCH | exact parity (6/6 metrics) |
| `24_string_parsing_filename_metadata` | 4.7 | 3.0 | MATCH | exact parity (6/6 metrics) |

- **Pure-IJ1 headless subset parity:** **6 / 6 macros matched (27 / 27 numeric & string metrics exact)**
- **PyFiji subset runtime:** **140.1 ms**
- **Headless IJ1 in-JVM runtime:** **225.4 ms**
- **Headless IJ1 wall-clock (including JVM cold startup):** **1,108.5 ms** (~7.9× slower end-to-end than PyFiji)
- **Headless coverage advantage:** The remaining **19 / 25** macros run headless cleanly in PyFiji
  without any bytecode patcher, whereas vanilla `ij-1.54p.jar` under `-Djava.awt.headless=true`
  throws `java.awt.HeadlessException` when commands construct `GenericDialog`, `RoiManager`, or
  `TextWindow` (`Results` / `Table.create`).

## IJ1 Macro Engine Bugs Fixed From This Corpus

Probing community macro idioms against headless ImageJ 1.54p uncovered two genuine Windows/POSIX
parity bugs in `src/pyfiji/ij1/macro_builtins_array_table.py`, both fixed with unit tests in
`tests/test_macro_corpus.py`:

1. **`File.saveString` / `File.append` CRLF newline expansion (`IJ.java:2210-2212`):**
   Java's `BufferedWriter(new FileWriter(path, append)).write(string)` writes `\n` verbatim on all
   platforms (12 bytes for `"hello\nworld\n"`, 3 bytes for `"a"` + `append("b")`), whereas Python's
   default text `open()` translated `\n` to `\r\n` on Windows (14 and 4 bytes). Fixed by passing
   `newline=""`.
2. **`File.getParent` / `File.getDirectory` trailing separator handling (`Functions.java:4407, 4418-4424`):**
   Java's `new java.io.File(path)` strips trailing separators and normalizes path separators before
   `getParent()`, so `File.getDirectory("/exp/run01/")` returns `"/exp/"` (the parent directory) and
   `File.getParent("/a/b/")` returns `"\a"`. Previously `os.path.dirname("/exp/run01/")` returned
   `"/exp/run01/"` (the same directory). Fixed via `_java_file_parent()`.

## Actionable Real-World Macro Gaps Discovered (For Future Briefs)

During initial corpus authoring, realistic community `.ijm` macros surfaced these IJ1
surfaces (all 6 now resolved in Batch 15):

- ~~`bitDepth()` (`Functions.java:217`, numeric built-in)~~ — **implemented in Batch 15 (`B15-3`)** (`BUILT_IDS` now 118 in `functions.py`)
- ~~`getThreshold(lower, upper)` (`Functions.java:153, 2043-2060`, predefined built-in)~~ — **implemented in Batch 15 (`B15-3`)**
- ~~`File.getName(path)` / `File.getNameWithoutExtension(path)` (`Functions.java:4407, 4410-4417`)~~ — **implemented in Batch 15 (`B15-3`)** (cross-platform `/` & `\` path handling)
- ~~`lastIndexOf(string, substring[, fromIndex])` (`Functions.java:222`)~~ — **implemented in Batch 15 (`B15-3`)**
- ~~`Analyzer.getRedirectImage()` (`Analyzer.java:346-364`, used by `Set Measurements... redirect=<title>` and `Analyze Particles...`)~~ — **implemented in Batch 15 (`B15-4`)** (`analyzer.py` + `particle_analyzer.py`)
- ~~`OvalRoi.draw()` (`OvalRoi.java:248-300`, `OVAL` selection drawing & `Overlay` `Flatten` via crisp `KEY_ANTIALIASING=OFF` `RasterPainter`)~~ — **implemented in Batch 15 (`B15-4`)** (`roi.py` + `raster_painter.py`)
