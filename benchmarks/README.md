# PyFiji Real-World ImageJ (`.ijm`) Macro Corpus & Benchmarks

`benchmarks/macro_corpus.py` exercises **40 realistic community bioimaging macros** written in
ImageJ's macro language (`.ijm`) against deterministically generated synthetic microscopy images
in temporary directories (no binary fixtures committed, no GUI windows opened, isolated prefs).

## Coverage (8 Bioimaging Categories, 40 Macros)

1. **Nuclei & Cell Counting (01–04, 26–27):** `Subtract Background...`, `Gaussian Blur...`,
   `setAutoThreshold` (`Otsu`, `Triangle`, `Huang`, `Li`, `Moments`, `Yen`), `getThreshold`,
   `bitDepth`, `Convert to Mask`, `Fill Holes`, `Watershed`, `Set Measurements...` (including
   `redirect=<image>` mask-to-fluorescence quantification), `Analyze Particles...`, `Measure`,
   `Find Maxima...`, `nResults` & `getResult`.
2. **Multi-Channel & Ratio (05–07, 29):** `Split Channels`, `Measure`, 32-bit `Image Calculator...`
   FRET acceptor/donor division, 16-bit to 32-bit illumination flat-field correction (`Divide...`,
   `Multiply...`, `Image Calculator... Divide create 32-bit`), LUTs (`Green`, `Magenta`),
   `Merge Channels...`, `Stack to RGB`.
3. **Z-Stack & Profiling (08–10, 30–33):** `Z Project...` (`Max Intensity`, `Average Intensity`,
   `Sum Slices`, `Standard Deviation`, `Median`), `nSlices` / `setSlice` / `getStatistics`
   focus-sweep profiling, line intensity profiling (`makeLine`, `ProfilePlot`-backed `getStatistics`,
   subpixel `getValue(x, y)` FWHM, `getValue("Length")`), 16-bit stack combined histogram &
   percentiles via `getRawStatistics`, contiguous & non-contiguous `Make Substack...`, and
   `Make Montage...` (full-scale & scaled bordered grids).
4. **ROI Manager Batch (11–13, 37):** `roiManager("Reset")`, `roiManager("Add")`,
   `roiManager("Count")`, `roiManager("Select", i)`, `roiManager("Measure")`,
   `roiManager("Save", ...)` zip export, particle-to-channel ROI transfer
   (`Analyze Particles... add`), and combined `Overlay.measure` + `RoiManager` multi-compartment
   summary aggregation.
5. **Batch Folder Processing (14–16, 38):** `setBatchMode(true)`, `getFileList`, `endsWith`,
   `open`, `File.makeDirectory`, `File.exists`, `saveAs("Tiff", ...)`, `saveAs("Results", ...)`,
   `saveAs("PNG", ...)`, `Table.create` / `Table.set` / `Table.sort` / `Table.renameColumn` /
   `Table.deleteColumn` / `Table.getColumn` / `Table.columnExists` / `Table.save`.
6. **Calibration & Figure Prep (17–19, 34):** `Properties...`, `Set Scale...`, `getPixelSize`,
   `Fire` LUT, `RGB Color`, `Scale Bar...`, `makeOval` crisp `Edit > Draw` (exact IJ1 perimeter
   pixels), `Overlay.addSelection`, `Overlay.size`, `Overlay.getType`, `Overlay.indexAt`,
   `Overlay.getBounds`, `Overlay.remove`, `Flatten`, `saveAs("PNG", ...)`.
7. **Morphology & Filtering (20–22, 28, 35–36):** `Open`, `Close-`, `Dilate`, `Erode`,
   `Fill Holes`, `Distance Map` (EDM), `Skeletonize`, `Median...`, `Unsharp Mask...`,
   `Find Edges`, 32-bit custom `Convolve...` kernels (normalized sharpening & zero-sum Laplacian),
   `RankFilters` (`Mean...`, `Variance...`, `Maximum...` − `Minimum...` Beucher gradient),
   `Duplicate...`, `Crop`, `Flip Vertically`, `Rotate 90 Degrees Left`, `Rotate... `, `Scale...`.
8. **Macro Language Idioms (23–25, 39–40):** `Array.sort`, `Array.getStatistics`, `Array.slice`,
   `Array.concat`, `Array.reverse`, `Array.getSequence`, `Array.findMaxima`, `Array.rankPositions`,
   `Array.filter`, `split`, `replace`, `substring`, `lastIndexOf`, `String.pad`, `String.join`,
   `File.saveString`, `File.length`, `File.getDirectory`, `File.getParent`, `File.getName`,
   `File.getNameWithoutExtension`, `bitDepth()`, `List.*`, `Math.constrain` / `Math.map` /
   `Math.log10`, user-defined functions & recursion, `getPixel`, `Table.create` / `Table.set` /
   `Table.get`.

## Reproducing

Run the full 40-macro PyFiji benchmark (PowerShell, from the repo/worktree root):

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

Run the fast CI pytest suite (no `jjs`, no tracemalloc second pass, completes in ~3–4 s):

```powershell
$env:PYTHONPATH = "$(Get-Location)\src"
& F:\PyFiji\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests/test_macro_corpus.py
```

## Measured Results (2026-11-24, Windows 11, Python 3.10 + NumPy/Pillow/tifffile)

Wall-clock time is measured in pass 1 without `tracemalloc` overhead; peak Python heap memory
(`tracemalloc.get_traced_memory()[1]`) is measured in an isolated second pass.

| # | Macro | Category | Status | Wall (ms) | Peak RAM (KB) | Summary |
| --- | --- | --- | --- | ---: | ---: | --- |
| 01 | `01_nuclei_watershed_count` | Nuclei & Cell Counting | PASS | 386.1 | 1366.1 | count=15, mean_area=240.1, mean_circ=0.896 |
| 02 | `02_spot_counting_find_maxima` | Nuclei & Cell Counting | PASS | 175.4 | 817.1 | spots=12, sbr=8.37 |
| 03 | `03_cell_morphometry_filter` | Nuclei & Cell Counting | PASS | 54.8 | 381.9 | count=5, round=5, feret=23.20, perim=72.67 |
| 04 | `04_threshold_methods_compare` | Nuclei & Cell Counting | PASS | 77.3 | 266.5 | methods=3, otsu=11.3%, tri=30.4%, huang=21.3% |
| 05 | `05_rgb_split_channel_means` | Multi-Channel & Ratio | PASS | 12.1 | 260.9 | R=37.62, G=41.82, B=14.95, R/G=0.900 |
| 06 | `06_fret_ratiometric_calc` | Multi-Channel & Ratio | PASS | 18.5 | 241.4 | center=1.7000, ratio_mean=1.610, ratio_max=1.700 |
| 07 | `07_multichannel_merge_composite` | Multi-Channel & Ratio | PASS | 185.5 | 589.2 | channels=2, composite=1, rgb_ch=1, saved=1 |
| 08 | `08_zstack_projections` | Z-Stack & Profiling | PASS | 146.3 | 684.6 | max=2723.8, avg=835.6, sum/avg=7.999 |
| 09 | `09_zstack_focus_profile` | Z-Stack & Profiling | PASS | 16.9 | 160.2 | best_slice=6/10, best_std=16.67, z_mean=22.05 |
| 10 | `10_substack_montage_summary` | Z-Stack & Profiling | PASS | 13.2 | 232.0 | sub_z=6, montage=192x128, saved=1 |
| 11 | `11_roimanager_grid_measure` | ROI Manager Batch | PASS | 20.9 | 81.5 | rois=9, rows=9, tile_mean=[46.2..196.2], after_reset=0 |
| 12 | `12_roimanager_particle_extract` | ROI Manager Batch | PASS | 32.8 | 152.7 | total=4, positive=2 |
| 13 | `13_roimanager_bg_subtract_roi` | ROI Manager Batch | PASS | 16.4 | 375.5 | bg=30.0, corr_avg=143.3, zip=1 |
| 14 | `14_batch_folder_segment_export` | Batch Folder Processing | PASS | 188.6 | 590.6 | processed=3, particles=25, masks=3, csvs=3 |
| 15 | `15_batch_qc_summary_table` | Batch Folder Processing | PASS | 18.6 | 105.7 | rows=4, avg_mean=64.72, csv=1 |
| 16 | `16_batch_crop_normalize_convert` | Batch Folder Processing | PASS | 527.9 | 376.7 | exported=3, all_exist=1, size=64x64 |
| 17 | `17_calibration_scalebar_figure` | Calibration & Figure Prep | PASS | 123.4 | 1209.6 | pw=0.25 µm, png=1, bar_changed=1 |
| 18 | `18_calibrated_particle_sizing` | Calibration & Figure Prep | PASS | 22.7 | 200.4 | count=2, area=49.81 um^2 (expected ~50.27) |
| 19 | `19_overlay_annotations_flatten` | Calibration & Figure Prep | PASS | 23.0 | 500.2 | overlay_size=3, flat=120x120, png=1 |
| 20 | `20_morphology_open_close_clean` | Morphology & Filtering | PASS | 26.0 | 500.8 | fg_raw=1919, fg_clean=1897, fg_final=1897 |
| 21 | `21_edge_enhance_unsharp_pipeline` | Morphology & Filtering | PASS | 84.8 | 1528.7 | med_std=51.61, usm_std=54.74, edge_mean=51.92 |
| 22 | `22_geometric_crop_rotate_flip` | Morphology & Filtering | PASS | 11.0 | 479.8 | crop=64x48, scaled=24x32, rot_mean=58.71 |
| 23 | `23_array_stats_sort_rank` | Macro Language Idioms | PASS | 3.0 | 33.3 | min=10, max=500, mean=101.25, trimmed=50.00 |
| 24 | `24_string_parsing_filename_metadata` | Macro Language Idioms | PASS | 5.1 | 81.0 | canonical='EXP04-B03-C02-Z007-T012', bytes=24, dir_parent='/exp/' |
| 25 | `25_recursion_functions_and_tables` | Macro Language Idioms | PASS | 9.1 | 79.8 | fact7=5040, gcd=6, diag_sum=360, table_size=10 |
| 26 | `26_redirect_mask_to_fluor_quant` | Nuclei & Cell Counting | PASS | 45.7 | 247.8 | bd=8/16, count=6, bright=4, mean_fluor=2750.0, direct=800.0 |
| 27 | `27_autothreshold_getthreshold_suite` | Nuclei & Cell Counting | PASS | 22.2 | 280.0 | bd=8, lo=[Tri=15,Li=32,Mom=83,Yen=53], fg%=[26.7,18.7,9.6,13.9] |
| 28 | `28_binary_distance_skeleton_morph` | Morphology & Filtering | PASS | 85.5 | 431.2 | filled_gain=16px, edm_max=9.00, skel_px=104 |
| 29 | `29_flatfield_16bit_32bit_correction` | Multi-Channel & Ratio | PASS | 25.7 | 983.7 | bd=16->32, raw_ratio=1.466, corr_ratio=1.000, scaled_ctr=3199.9 |
| 30 | `30_line_intensity_profile_fwhm` | Z-Stack & Profiling | PASS | 47.9 | 82.3 | len=72.0, mean=58.28, peak=240.0@48.0, fwhm=11.00 |
| 31 | `31_zstack_stddev_median_project` | Z-Stack & Profiling | PASS | 13.2 | 493.4 | sd_bd=32, sd_blink=1264.9, sd_static=0.0, med_static=2200, med_blink=200 |
| 32 | `32_stack_raw_histogram_percentiles` | Z-Stack & Profiling | PASS | 361.1 | 287.6 | bd=16, slices=6, px=24576, p10=49, p50=97, p95=515 |
| 33 | `33_substack_montage_labeled_grid` | Z-Stack & Profiling | PASS | 29.0 | 195.0 | sub_z=6, montage=100x66, bd=8, pw=0.5, saved=1 |
| 34 | `34_oval_edit_draw_and_overlay_flatten` | Calibration & Figure Prep | PASS | 13.0 | 422.4 | drawn_px=100, ov_size=2, ov_type=1, hit=0, flat_bd=24, png=1 |
| 35 | `35_convolve_custom_kernel_laplacian` | Morphology & Filtering | PASS | 12.7 | 690.9 | bd=32, std=54.95->58.89, lap=[-34.3..87.5] |
| 36 | `36_rank_filters_variance_minmax` | Morphology & Filtering | PASS | 98.6 | 459.6 | mean_std=59.98, var_mean=104.5, grad_mean=43.08, grad_max=214 |
| 37 | `37_multi_roi_overlay_and_manager_summary` | ROI Manager Batch | PASS | 21.8 | 110.0 | ov=4, rm=4, avg=136.25, table=4, csv=1 |
| 38 | `38_table_sort_and_custom_csv_export` | Batch Folder Processing | PASS | 8.4 | 59.0 | rows=6, sorted=C04..C02, top3=245.0, csv=129B |
| 39 | `39_cross_platform_path_parsing_b15` | Macro Language Idioms | PASS | 2.8 | 32.3 | posix=plate_A02.ome.tif, win=ctrl_01, parents=exp01/Exp_02, dots=9,13 |
| 40 | `40_bitdepth_array_peaks_list_math` | Macro Language Idioms | PASS | 5.3 | 47.6 | depths=8,16,24,32, peaks=3 (top=7), filt=2, list=2, map=50 |

- **Pass rate:** **40 / 40 (100%)**
- **Cumulative PyFiji runtime (all 40 macros):** **2,991.9 ms** (~3.0 s total, median 22.85 ms/macro)
- **Max per-macro peak `tracemalloc`:** **1,528.7 KB** (~1.5 MB)

## Headless ImageJ 1.54p (`ij-1.54p.jar`) Parity & Runtime Comparison

Comparing against vanilla `C:\Utility\Fiji.app\jars\ij-1.54p.jar` invoked via bundled Zulu JDK 8
`jjs.exe -J-Djava.awt.headless=true` (with `Menus.pluginsTable` seeded via reflection from
`IJ_Props.txt` + core built-in commands):

| Macro | PyFiji (ms) | IJ1 in-JVM (ms) | Parity | Details |
| --- | ---: | ---: | --- | --- |
| `04_threshold_methods_compare` | 77.3 | 76.6 | MATCH | exact parity (4/4 metrics) |
| `09_zstack_focus_profile` | 16.9 | 14.7 | MATCH | exact parity (4/4 metrics) |
| `19_overlay_annotations_flatten` | 23.0 | 91.3 | MATCH | exact parity (4/4 metrics) |
| `20_morphology_open_close_clean` | 26.0 | 16.3 | MATCH | exact parity (3/3 metrics) |
| `23_array_stats_sort_rank` | 3.0 | 0.8 | MATCH | exact parity (6/6 metrics) |
| `24_string_parsing_filename_metadata` | 5.1 | 3.1 | MATCH | exact parity (6/6 metrics) |
| `27_autothreshold_getthreshold_suite` | 22.2 | 16.6 | MATCH | exact parity (11/11 metrics) |
| `28_binary_distance_skeleton_morph` | 85.5 | 22.0 | MATCH | exact parity (3/3 metrics) |
| `30_line_intensity_profile_fwhm` | 47.9 | 16.5 | MATCH | exact parity (5/5 metrics) |
| `32_stack_raw_histogram_percentiles` | 361.1 | 17.8 | MATCH | exact parity (6/6 metrics) |
| `34_oval_edit_draw_and_overlay_flatten` | 13.0 | 11.5 | MATCH | exact parity (8/8 metrics) |
| `39_cross_platform_path_parsing_b15` | 2.8 | 0.7 | MATCH | exact parity (10/10 metrics) |
| `40_bitdepth_array_peaks_list_math` | 5.3 | 2.1 | MATCH | exact parity (9/9 metrics) |

- **Pure-IJ1 headless subset parity:** **13 / 13 macros matched (79 / 79 numeric & string metrics exact)**
- **PyFiji subset runtime:** **689.0 ms**
- **Headless IJ1 in-JVM runtime:** **290.0 ms** (dominated by Python interpreter loop in macro 32's 4,200-step histogram accumulation)
- **Headless IJ1 wall-clock (including JVM cold startup):** **1,258.2 ms** (~1.8× slower end-to-end than PyFiji)
- **Headless coverage advantage:** The remaining **27 / 40** macros run headless cleanly in PyFiji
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

## Actionable Real-World Macro Gaps & IJ1 Findings

### Resolved in Batch 15 (Now Exercised in Macros 26–40)

- ~~`bitDepth()` (`Functions.java:217`, numeric built-in)~~ — **implemented in Batch 15 (`B15-3`)** (`BUILT_IDS` = 118 in `functions.py`); verified in macros 26, 27, 29, 31, 32, 33, 34, 35, 40.
- ~~`getThreshold(lower, upper)` (`Functions.java:153, 2043-2060`, predefined built-in)~~ — **implemented in Batch 15 (`B15-3`)**; verified in macro 27 (11/11 exact parity).
- ~~`File.getName(path)` / `File.getNameWithoutExtension(path)` (`Functions.java:4407, 4410-4417`)~~ — **implemented in Batch 15 (`B15-3`)**; verified in macro 39 (10/10 exact parity).
- ~~`lastIndexOf(string, substring[, fromIndex])` (`Functions.java:222`)~~ — **implemented in Batch 15 (`B15-3`)**; note that IJ1 1.54p's macro parser only accepts the 2-argument form (verified in macro 39), while PyFiji also supports Java's optional 3rd `fromIndex` argument.
- ~~`Analyzer.getRedirectImage()` (`Analyzer.java:346-364`, used by `Set Measurements... redirect=<title>` and `Analyze Particles...`)~~ — **implemented in Batch 15 (`B15-4`)**; verified in macro 26.
- ~~`OvalRoi.draw()` (`OvalRoi.java:248-300`, `Edit > Draw` & crisp `KEY_ANTIALIASING=OFF` `RasterPainter`)~~ — **implemented in Batch 15 (`B15-4`)**; verified in macro 34 (exact 100-pixel `OvalRoi` `Edit > Draw` parity against headless IJ1 1.54p).

### New Gaps & IJ1 Quirks Surfaced While Authoring Macros 26–40 (For Future Briefs)

1. **`getProfile()` array built-in (`Functions.java`, `mc.GET_PROFILE`):** Not yet in `BUILT_IDS` (118). `ProfilePlot(imp).get_profile()` is already transcribed and powers `makeLine` + `getStatistics` (macro 30), so wiring `getProfile()` into `macro_builtins_image_io.py` is a small, high-value follow-up brief.
2. **Antialiased `OvalRoi` `Overlay` `Flatten` (`raster_painter.py`):** `makeOval` + `Edit > Draw` and crisp `KEY_ANTIALIASING=OFF` `RasterPainter.draw_oval`/`fill_oval` match IJ1 byte-for-byte, whereas `Overlay.addSelection` leaves `Roi.anti_alias=True` (IJ1 default), which `RasterPainter` intentionally refuses per `docs/wayfinder/flatten-reference.tsv` (14 blended edge colors under Java2D `KEY_ANTIALIASING=ON`).
3. **`Binary.outline` + `setSnapshotCopyMode(true)` under `Prefs.blackBackground=true` (`Binary.java:122,163-167`, `BinaryProcessor.java:27`):** When invoked via `run("Outline")` with `Prefs.blackBackground=true`, vanilla IJ1 1.54p's `PlugInFilterRunner` captures an un-inverted snapshot before `Binary.outline` calls `ip.invert()`, and `BinaryProcessor.process` reads `parent.getPixelsCopy()` (which returns that un-inverted snapshot when `snapshotCopyMode` is set), producing the 1-px *outer* halo (260 px on macro 28's T-vessel) rather than `ByteProcessor.outline()`'s 1-px *inner* boundary (252 px, which PyFiji currently produces).
4. **One-argument `setColor(value)` numeric overload (`Functions.java:794-875`):** Refused by name while 3-argument `setColor(r, g, b)` is built; needed for macros that draw synthetic 16-bit/32-bit calibrated intensities directly with `setColor(1000); run("Fill");`.
