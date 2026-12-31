# Fijera Real-World ImageJ (`.ijm`) Macro Corpus & Benchmarks

`benchmarks/macro_corpus.py` exercises **240 realistic in-repo regression bioimaging macros** written in
ImageJ's macro language (`.ijm`) against deterministically generated synthetic microscopy images
in temporary directories (no binary fixtures committed to git, no GUI windows opened, isolated prefs).
Both `benchmarks/macro_corpus.py` and `benchmarks/python_script_corpus.py` (50 scripts) import their
deterministic generators, isolated runtime, metric/result parsers, differential oracle, and
`CONTRACT_SCHEMA_VERSION = "1.0"` validators from the shared grading core **`fijera.bench_core`**
([ADR 0024](../docs/adr/0024-bench-core-and-contracts.md),
[`docs/bench-contracts.md`](../docs/bench-contracts.md)).
`benchmarks/api_bench.py` complements the macro corpus with a pure display-free (zero `PySide6`)
**22-benchmark** Python API & I/O benchmark suite (`5` core + `17` Layer-B bioimaging) covering
`to_numpy`, `TiffVirtualStack`, `labels_to_rois` / `rois_to_labels`, `save_ome_tiff`,
`run_batch_folder`, and the cleanroom Layer-B bioimaging workflows, plus separate opt-in
`--suite layerb2` (`4` rows), `--suite layerb3` (`4` rows), `--suite scale` (`7` rows),
`--suite hotspots`, and `--suite perf_targets` suites.

## Coverage (12 Bioimaging Categories, 240 Macros)

Macros `01–100` cover core ImageJ 1.x nuclei/cell counting, multi-channel ratios, Z-stacks, ROI Manager, batch folder processing, calibration, morphology, and macro idioms; macros `101–240` extend coverage across Layer-B bioimaging workflows (3D morphology & watershed, colocalization & Costes, LAP tracking, RL-TV/Wiener deconvolution, spectral unmixing/FRET/FRAP, 2D stitching & rigid registration, Frangi/Dijkstra filament tracing, cytoplasm Voronoi & GLCM texture, declarative pipelines, optical flow/PIV, SMLM, kymograph/structure-tensor profiling, isotropic 3D volumes, EDOF/NLM denoising, calcium timeseries, pathology H-score, local thickness/trabecular/Sholl/fractal morphometry, trainable pixel/object classification, and Fourier/wavelets/phasors/TIE).

1. **Nuclei & Cell Counting (01–04, 26–27, 48, 55, 61, 75, 77, 83, 91, 98):** `Subtract Background...`, `Gaussian Blur...`,
   `getList("threshold.methods")`, `setAutoThreshold` (`Otsu`, `Triangle`, `Huang`, `Li`, `Moments`, `Yen`), `Auto Threshold`
   (`Default`, `Otsu`, `Moments`, `Yen`, `Triangle`, `MinError`), `getThreshold`,
   `bitDepth`, `Convert to Mask`, `Fill Holes`, `Watershed`, `Set Measurements...` (including
   `redirect=<image>` mask-to-fluorescence quantification), `Analyze Particles...` (including
   `show=Overlay` + `Overlay.measure`, `show=Masks`, `show=[Count Masks]`, `show=Outlines`,
   `show=[Bare Outlines]`, `show=Ellipses`, `in_situ`, `circularity`, and `four` 4-connected),
   `Find Maxima...`, `nResults` & `getResult`, `getMinAndMax`, `getHistogram`, `Table.applyMacro`
   derived circularity/SNR, `Table.saveColumnHeaders`, `Histogram`, `Table.showHistogramTable`,
   `Table.list`, `Table.setLocationAndSize`, and `Table.setSelection` / `getSelectionStart` / `getSelectionEnd`.
2. **Multi-Channel & Ratio (05–07, 29, 41–42, 46, 52, 58, 64, 66, 76, 84, 99):** `Split Channels`, `Measure`, 32-bit
   `Image Calculator...` FRET acceptor/donor division & binary `AND` colocalization (Manders M1/M2
   & Jaccard), `Dialog.addImageChoice` / `getImageChoice` ratiometric selection, 16-bit to 32-bit
   illumination flat-field correction (`Divide...`, `Multiply...`, `Image Calculator... Divide create 32-bit`),
   `setOption("ScaleConversions", true/false)` 16-to-8-bit dynamic-range scaling vs clamping,
   LUTs (`Green`, `Magenta`, `CompositeImage` per-channel `getLut`/`setLut`), `Merge Channels...`, `Make Composite`, `Stack.setDimensions`,
   `Stack.setDisplayMode` / `Stack.getDisplayMode`, `Stack.setActiveChannels` / `Stack.getActiveChannels` /
   `Stack.toggleChannel`, per-channel `Duplicate...` + `Z Project...` + `OME-TIFF...` round-trip,
   `CompositeImage` `Straighten...` + wide-line `getProfile()`,
   `AVI_Writer` (`AVI... ` PNG, JPEG, and Uncompressed save + `open()` re-open round-trip on composite
   + labeled overlay hyperstacks), and `Stack to RGB`.
3. **Z-Stack & Profiling (08–10, 30–33, 43, 47, 54, 56, 70, 82, 89, 94):** `Z Project...` (`Max Intensity`, `Average Intensity`,
   `Sum Slices`, `Standard Deviation`, `Median`), `nSlices` / `setSlice` / `getStatistics`
   focus-sweep profiling, 2-arg single-slice TIFF `open(path, n)`, `File.setDefaultDir` / `File.getDefaultDir` / `File.openSequence` multi-TIFF
   sequence loading, `Stack.swap`, `Stack.getStatistics`, `Stack.setXUnit` / `getUnits`, `IJ.renameResults`,
   `String.copyResults` / `String.paste`, `Table.setSelection` / `getSelectionStart` / `getSelectionEnd`,
   line, angle & polyline intensity profiling (`makeLine`, `ANGLE` `Measure`, multi-segment `POLYLINE` `Measure` & `Plot Profile`, `Straighten...`, wide-line `getProfile()`, `Table.showArrays` multi-channel profile
   publishing, kymograph matrix assembly, `Array.getStatistics`, `getValue("Length")`),
   16-bit stack combined histogram & percentiles via `getRawStatistics`, contiguous & non-contiguous
   `Make Substack...`, and `Make Montage...` (full-scale & scaled bordered grids).
4. **ROI Manager Batch (11–13, 37, 59, 65, 81, 92–93):** `roiManager("Reset")`, `roiManager("Add")`,
   `roiManager("Count")`, `roiManager("Select", i)`, `roiManager("Measure")`,
   `roiManager("Update")`, `roiManager("Rename", ...)`, `roiManager("Sort")`, `roiManager("List")`,
   `roiManager("Remove Slice Info")`, `roiManager("Draw")` / `"Fill"` / `"Label"`,
   `roiManager("multi-measure measure_all one")`, `roiManager("Show All with labels")`,
   `roiManager("Set Color"` / `"Set Fill Color"` / `"Set Line Width")`, `roiManager("Associate"` / `"UseNames")`,
   `roiManager("Translate", dx, dy)`, `roiManager("Save", ...)` & `open(RoiSet.zip)` round-trip, particle-to-channel ROI transfer
   (`Analyze Particles... add`), `Table.applyMacro` outlier flagging + `File.open` QC summary,
   `String.copy` / `String.copyResults` / `String.paste`, `IJ.renameResults` (1- & 2-arg), and
   combined `Overlay.measure` + `RoiManager` multi-compartment summary aggregation.
5. **Batch Folder Processing (14–16, 38, 45, 50, 60, 69, 80, 90, 100):** `setBatchMode(true)`, `getFileList`, `endsWith`,
   `open` (1-arg, 2-arg `open(path, n)`, and `RoiSet.zip`), `File.setDefaultDir` / `File.getDefaultDir`, `IJ.redirectErrorMessages`, `File.openSequence`,
   `File.makeDirectory`, `File.exists`, `saveAs("Tiff", ...)`, `saveAs("Results", ...)`, `saveAs("PNG", ...)`,
   `Images to Stack`, `Dialog.create` / `addString` / `addChoice` / `addCheckbox` / `addRadioButtonGroup` /
   `show` parameterized sub-macro execution (`Run...`), `Auto Threshold` + `Analyze Particles...` (`show=Overlay`, `show=[Count Masks]`, `circularity`)
   + `Overlay.measure` screening, `Table.create` / `Table.set` / `Table.applyMacro` / `Table.sort` /
   `Table.renameColumn` / `Table.deleteColumn` / `Table.getColumn` / `Table.columnExists` / `Table.save`,
   `File.open`/`File.close` TSV reporting, and `File.saveString` JSON QC reports.
6. **Calibration & Figure Prep (17–19, 34, 44, 57, 63, 71–72, 78, 85, 95):** `Properties...`, `Set Scale...`, `getPixelSize`,
   `getVoxelSize`, `toScaled` / `toUnscaled`, `calibrate`, `setRGBWeights`, `getImageID` / `isActive`,
   `doWand`, `selectionType` / `selectionContains` / `getSelectionBounds` / `getSelectionCoordinates`,
   `Stack.setXUnit` / `YUnit` / `ZUnit` / `TUnit` / `setUnits` / `getUnits` /
   `setFrameRate` / `setFrameInterval` / `setPosition` / `getStatistics`, calibrated 4D/5D `OME-TIFF...`
   (`Deflate`) export & `open()` round-trip, `Fire` LUT, custom `.lut` loading via `Executer` / `LutLoader`
   (`run("LUT... ", "path=...")`, `getLut`, `saveAs("LUT", ...)`), `RGB Color`, `Scale Bar...`, `makeOval`
   crisp `Edit > Draw` (exact IJ1 perimeter pixels), rounded `makeRectangle(x, y, w, h, arcSize)`, Ruling R2 `Overlay.*` (`addSelection`, `drawLabels`,
   `useNamesAsLabels`, `setLabelFontSize`, `setLabelColor`, `selectable`, `setStrokeColor`, `setStrokeWidth`,
   `copy`/`paste`, `fill`, `measure`, `hidden`, `size`, `getType`, `indexAt`, `getBounds`, `remove`, `flatten`),
   `Overlay Options...` (`hide`, `show`, `set`, `apply`), `Flatten`, and `saveAs("PNG", ...)`.
7. **Morphology & Filtering (20–22, 28, 35–36, 49, 67–68, 73, 87, 96):** `Open`, `Close-`, `Dilate`, `Erode`,
   `Fill Holes`, `Distance Map` (EDM), `Ultimate Points`, `Watershed`, `Voronoi`, `Skeletonize`,
   `Outline` (including `setOption("BlackBackground", true/false)` polarity workflows), `Median...`,
   `Unsharp Mask...`, `Find Edges`, 32-bit custom `Convolve...` kernels (normalized sharpening &
   zero-sum Laplacian), `RankFilters` (`Mean...`, `Variance...`, `Maximum...` − `Minimum...` Beucher
   gradient), `Duplicate...`, `Crop`, `Flip Vertically`, `Rotate 90 Degrees Left`, `Rotate 90 Degrees Right`
   & `Rotate... ` (`Overlay.rotate` wiring in `Transformer` and `Rotator`), `Size...` bicubic downsize,
   `Scale...`, `setOption("Bicubic", true/false)`, fractional bilinear / 1-arg linear `getPixel`,
   `setLineWidth`, `drawLine`/`moveTo`/`lineTo`/`drawRect`/`fillRect`/`drawOval`/`fillOval`, `snapshot`/`reset`, `setupUndo`, and `changeValues`.
8. **Macro Language Idioms (23–25, 39–40, 51, 53, 62, 74, 79, 86, 88, 97):** `Array.sort`, `Array.getStatistics`, `Array.slice`,
   `Array.concat`, `Array.reverse`, `Array.getSequence`, `Array.findMaxima`, `Array.rankPositions`,
   `Array.filter`, `split`, `replace`, `substring`, `lastIndexOf`, `trim`, `charAt`, `String.pad`, `String.join`,
   `String.format`, `String.trim`, `getVersion`, `isNaN`, `random("seed")` / `random("gaussian")`, `setMetadata`/`getMetadata`, `getDateAndTime`, `save`, `Dialog.createNonBlocking`, `Dialog.addMessage(msg, size, color)`, `Dialog.addNumber` (2-arg & 5-arg) /
   `addSlider` / `addCheckboxGroup` / `addToSameRow`, `print("[Title]", ...)` window commands (`\Headings:`, `\Update:`, `\UpdateN:`, `\Clear`, `\Close`), `Table.setSelection` / `getSelectionStart` /
   `getSelectionEnd`, `Image > Show Info...` (`Overlay.is_selectable()`), `Plugins > Utilities > Threads`
   (`ThreadLister`), `IJ.checksum` (MD5/SHA-256) / `IJ.getFullVersion` / `IJ.deleteRows`, `File.open` /
   `print(f, ...)` / `File.close` / `File.openAsRawString`, `File.saveString`, `File.length`,
   `File.getDirectory`, `File.getParent`, `File.getName`, `File.getNameWithoutExtension`, `bitDepth()`,
   1-arg `setColor(value)` + `Fill`, `List.*`, `Math.constrain` / `Math.map` / `Math.log10`, user-defined
   functions & recursion, `getPixel`, `Table.create` / `Table.set` / `Table.get`.

## Reproducing

Run these from the repository root with the virtual environment active. (Inside a
`git worktree`, also point `PYTHONPATH` at the worktree's `src/` — see
[`CONTRIBUTING.md`](../CONTRIBUTING.md).)

For the patched ImageJ comparison, see [Headless Dual-Engine Conformance](#headless-dual-engine-conformance).

Run the full 240-macro Fijera benchmark. The recorded **240/240** result counts passes against the corpus’s in-repo assertions.

```bash
python benchmarks/macro_corpus.py
```

Run the display-free Fijera benchmarks. `--suite all` runs the 22 API and I/O rows. `--scaling` adds the virtual TIFF read check.

```bash
python benchmarks/api_bench.py --suite all
python benchmarks/api_bench.py --suite all --json
python benchmarks/api_bench.py --suite all --scaling
python benchmarks/api_bench.py --suite layerb2 --json
python benchmarks/api_bench.py --suite layerb3 --json
python benchmarks/api_bench.py --suite scale --json
python benchmarks/api_bench.py --suite hotspots --json
python benchmarks/api_bench.py --suite perf_targets --json
```

- `--suite scale` measures large Fijera 2D, 3D, streaming, and parallel batch workloads.
- `--suite hotspots` measures Fijera operations such as composite rendering, 3D projection, spectral unmixing, tracking, rank filtering, and macro execution.
- `--suite perf_targets` runs Fijera TIFF I/O, Euclidean distance transform, rolling-ball background subtraction, and spatial statistics benchmarks with result checks.

Run with matched headless ImageJ 1.54p (`jjs -J-Djava.awt.headless=true` against
`C:\Utility\Fiji.app\jars\ij-1.54p.jar`) numeric parity & timing comparison:

```bash
python benchmarks/macro_corpus.py --compare-fiji
```

Run the fast CI pytest suite (no `jjs`, no tracemalloc second pass, completes in ~5 s):

```bash
python -m pytest -q -p no:cacheprovider tests/test_macro_corpus.py
```

## Measured Results (`v0.5.0`, 2026-12-07, Windows 11, Python 3.10 + NumPy 2.2.6)

Wall-clock time is measured in pass 1 without `tracemalloc` overhead; peak Python heap memory
(`tracemalloc.get_traced_memory()[1]`) is measured in an isolated second pass.

### 240-Macro Corpus Summary by Category (`benchmarks/macro_corpus.py`)

| Category | Macros | Passed | Wall (ms) | Max Peak RAM (KB) |
| --- | ---: | ---: | ---: | ---: |
| Nuclei & Cell Counting | 23 | 23/23 | 2204.4 | 1594.9 |
| Multi-Channel & Ratio | 26 | 26/26 | 3219.5 | 1286.3 |
| Z-Stack & Profiling | 30 | 30/30 | 1752.4 | 3135.2 |
| ROI Manager Batch | 20 | 20/20 | 518.6 | 2281.6 |
| Batch Folder Processing | 27 | 27/27 | 2148.0 | 2277.8 |
| Calibration & Figure Prep | 27 | 27/27 | 1060.7 | 7791.0 |
| Morphology & Filtering | 21 | 21/21 | 1296.2 | 5982.8 |
| Macro Language Idioms | 25 | 25/25 | 665.7 | 2318.8 |
| Frequency & Filtering | 7 | 7/7 | 335.4 | 2161.9 |
| Stacks & Time-Lapse | 14 | 14/14 | 1036.3 | 2267.0 |
| Segmentation & Thresholding | 6 | 6/6 | 271.0 | 1639.6 |
| Results & Table Pipelines | 14 | 14/14 | 1110.8 | 4484.2 |

- **Pass rate (full corpus):** **240 / 240 (100%)**
- **Cumulative PyFiji runtime (all 240 macros):** **15,619.0 ms** (~15.6 s total)
- **Max per-macro peak `tracemalloc`:** **7,791.0 KB** (~7.6 MB)

<details>
<summary>Baseline per-macro breakdown for macros 01–100 (measured 2026-11-27)</summary>

| # | Macro | Category | Status | Wall (ms) | Peak RAM (KB) | Summary |
| --- | --- | --- | --- | ---: | ---: | --- |
| 01 | `01_nuclei_watershed_count` | Nuclei & Cell Counting | PASS | 374.2 | 1366.2 | count=15, mean_area=240.1, mean_circ=0.896 |
| 02 | `02_spot_counting_find_maxima` | Nuclei & Cell Counting | PASS | 167.6 | 817.2 | spots=12, sbr=8.37 |
| 03 | `03_cell_morphometry_filter` | Nuclei & Cell Counting | PASS | 50.1 | 381.9 | count=5, round=5, feret=23.20, perim=72.67 |
| 04 | `04_threshold_methods_compare` | Nuclei & Cell Counting | PASS | 72.7 | 266.8 | methods=3, otsu=11.3%, tri=30.4%, huang=21.3% |
| 05 | `05_rgb_split_channel_means` | Multi-Channel & Ratio | PASS | 10.9 | 260.9 | R=37.62, G=41.82, B=14.95, R/G=0.900 |
| 06 | `06_fret_ratiometric_calc` | Multi-Channel & Ratio | PASS | 16.2 | 235.8 | center=1.7000, ratio_mean=1.610, ratio_max=1.700 |
| 07 | `07_multichannel_merge_composite` | Multi-Channel & Ratio | PASS | 148.2 | 589.2 | channels=2, composite=1, rgb_ch=1, saved=1 |
| 08 | `08_zstack_projections` | Z-Stack & Profiling | PASS | 135.1 | 684.1 | max=2723.8, avg=835.6, sum/avg=7.999 |
| 09 | `09_zstack_focus_profile` | Z-Stack & Profiling | PASS | 13.4 | 159.8 | best_slice=6/10, best_std=16.67, z_mean=22.05 |
| 10 | `10_substack_montage_summary` | Z-Stack & Profiling | PASS | 13.0 | 232.0 | sub_z=6, montage=192x128, saved=1 |
| 11 | `11_roimanager_grid_measure` | ROI Manager Batch | PASS | 17.0 | 81.5 | rois=9, rows=9, tile_mean=[46.2..196.2], after_reset=0 |
| 12 | `12_roimanager_particle_extract` | ROI Manager Batch | PASS | 27.1 | 151.7 | total=4, positive=2 |
| 13 | `13_roimanager_bg_subtract_roi` | ROI Manager Batch | PASS | 14.4 | 376.1 | bg=30.0, corr_avg=143.3, zip=1 |
| 14 | `14_batch_folder_segment_export` | Batch Folder Processing | PASS | 181.2 | 593.5 | processed=3, particles=25, masks=3, csvs=3 |
| 15 | `15_batch_qc_summary_table` | Batch Folder Processing | PASS | 18.0 | 105.7 | rows=4, avg_mean=64.72, csv=1 |
| 16 | `16_batch_crop_normalize_convert` | Batch Folder Processing | PASS | 471.7 | 381.4 | exported=3, all_exist=1, size=64x64 |
| 17 | `17_calibration_scalebar_figure` | Calibration & Figure Prep | PASS | 119.1 | 1209.6 | pw=0.25 µm, png=1, bar_changed=1 |
| 18 | `18_calibrated_particle_sizing` | Calibration & Figure Prep | PASS | 20.7 | 200.4 | count=2, area=49.81 um^2 (expected ~50.27) |
| 19 | `19_overlay_annotations_flatten` | Calibration & Figure Prep | PASS | 21.7 | 499.2 | overlay_size=3, flat=120x120, png=1 |
| 20 | `20_morphology_open_close_clean` | Morphology & Filtering | PASS | 24.5 | 499.9 | fg_raw=1919, fg_clean=1897, fg_final=1897 |
| 21 | `21_edge_enhance_unsharp_pipeline` | Morphology & Filtering | PASS | 79.2 | 1530.6 | med_std=51.61, usm_std=54.74, edge_mean=51.92 |
| 22 | `22_geometric_crop_rotate_flip` | Morphology & Filtering | PASS | 7.5 | 478.2 | crop=64x48, scaled=24x32, rot_mean=58.71 |
| 23 | `23_array_stats_sort_rank` | Macro Language Idioms | PASS | 2.4 | 33.5 | min=10, max=500, mean=101.25, trimmed=50.00 |
| 24 | `24_string_parsing_filename_metadata` | Macro Language Idioms | PASS | 4.8 | 72.6 | canonical='EXP04-B03-C02-Z007-T012', bytes=24, dir_parent='/exp/' |
| 25 | `25_recursion_functions_and_tables` | Macro Language Idioms | PASS | 8.5 | 98.2 | fact7=5040, gcd=6, diag_sum=360, table_size=10 |
| 26 | `26_redirect_mask_to_fluor_quant` | Nuclei & Cell Counting | PASS | 40.7 | 247.4 | bd=8/16, count=6, bright=4, mean_fluor=2750.0, direct=800.0 |
| 27 | `27_autothreshold_getthreshold_suite` | Nuclei & Cell Counting | PASS | 19.3 | 284.1 | bd=8, lo=[Tri=15,Li=32,Mom=83,Yen=53], fg%=[26.7,18.7,9.6,13.9] |
| 28 | `28_binary_distance_skeleton_morph` | Morphology & Filtering | PASS | 87.2 | 431.4 | filled_gain=16px, edm_max=9.00, skel_px=104, outline_px=260 |
| 29 | `29_flatfield_16bit_32bit_correction` | Multi-Channel & Ratio | PASS | 23.9 | 988.1 | bd=16->32, raw_ratio=1.466, corr_ratio=1.000, scaled_ctr=3199.9 |
| 30 | `30_line_intensity_profile_fwhm` | Z-Stack & Profiling | PASS | 21.2 | 67.0 | len=72.0, n=73, mean=57.75, peak=240.0@48.0, fwhm=10.00 |
| 31 | `31_zstack_stddev_median_project` | Z-Stack & Profiling | PASS | 12.0 | 497.5 | sd_bd=32, sd_blink=1264.9, sd_static=0.0, med_static=2200, med_blink=200 |
| 32 | `32_stack_raw_histogram_percentiles` | Z-Stack & Profiling | PASS | 332.7 | 287.4 | bd=16, slices=6, px=24576, p10=49, p50=97, p95=515 |
| 33 | `33_substack_montage_labeled_grid` | Z-Stack & Profiling | PASS | 22.7 | 195.3 | sub_z=6, montage=100x66, bd=8, pw=0.5, saved=1 |
| 34 | `34_oval_edit_draw_and_overlay_flatten` | Calibration & Figure Prep | PASS | 8.9 | 421.7 | drawn_px=100, ov_size=2, ov_type=1, hit=0, flat_bd=24, png=1 |
| 35 | `35_convolve_custom_kernel_laplacian` | Morphology & Filtering | PASS | 11.4 | 691.1 | bd=32, std=54.95->58.89, lap=[-34.3..87.5] |
| 36 | `36_rank_filters_variance_minmax` | Morphology & Filtering | PASS | 94.5 | 453.0 | mean_std=59.98, var_mean=104.5, grad_mean=43.08, grad_max=214 |
| 37 | `37_multi_roi_overlay_and_manager_summary` | ROI Manager Batch | PASS | 20.2 | 110.7 | ov=4, rm=4, avg=136.25, table=4, csv=1 |
| 38 | `38_table_sort_and_custom_csv_export` | Batch Folder Processing | PASS | 7.9 | 60.0 | rows=6, sorted=C04..C02, top3=245.0, csv=129B |
| 39 | `39_cross_platform_path_parsing_b15` | Macro Language Idioms | PASS | 2.7 | 32.3 | posix=plate_A02.ome.tif, win=ctrl_01, parents=exp01/Exp_02, dots=9,13 |
| 40 | `40_bitdepth_array_peaks_list_math` | Macro Language Idioms | PASS | 6.1 | 54.3 | depths=8,16,24,32, fill16=1000, fill32=12.5, peaks=3 (top=7), filt=2, list=2, map=50 |
| 41 | `41_hyperstack_dimensions_display_mode` | Multi-Channel & Ratio | PASS | 274.8 | 125.9 | dims=3x2x2, hyper=1, modes=composite->color->grayscale->composite |
| 42 | `42_hyperstack_active_channels_toggle` | Multi-Channel & Ratio | PASS | 13.2 | 201.3 | act=11100000->10100000->11100000, rgb_off=(200,0,100), rgb_on=(200,150,100) |
| 43 | `43_stack_swap_and_statistics` | Z-Stack & Profiling | PASS | 407.5 | 1658.9 | vox=18432, s1:234.2->1812.2, s5:1812.2->234.2, stack_mean=496.6 |
| 44 | `44_ome_tiff_hyperstack_roundtrip` | Calibration & Figure Prep | PASS | 51.4 | 1615.9 | dims=2x3x2, vox=(0.325,1.25 µm), mean=733.00, px=1332 |
| 45 | `45_dialog_parameterized_workflow` | Batch Folder Processing | PASS | 48.8 | 371.1 | sample=HeLa_DAPI, method=Otsu, fill=1, pol=Dark_BG, count=8 |
| 46 | `46_multichannel_colocalization_macro` | Multi-Channel & Ratio | PASS | 13.5 | 647.0 | c1=1268, c2=1268, ov=634, M1=0.500, M2=0.500, J=0.333 |
| 47 | `47_kymograph_reslice_profile` | Z-Stack & Profiling | PASS | 120.5 | 129.4 | frames=12, kymo=80x12, x=14->58, v=4.00 px/fr |
| 48 | `48_auto_threshold_batch_comparison` | Nuclei & Cell Counting | PASS | 29.4 | 511.2 | methods=6, lo=[520..11200], fg%=[11.3..65.1], otsu=13.3% |
| 49 | `49_watershed_distance_voronoi_analysis` | Morphology & Filtering | PASS | 665.5 | 1070.8 | edm=10.0, ult=8, ws=8, round=7, fluor=2104.4 |
| 50 | `50_end_to_end_assay_report` | Batch Folder Processing | PASS | 432.2 | 1894.4 | wells=3, nuclei=18, vox=27648, csv=1, json=141B |
| 51 | `51_dialog_numeric_slider_workflow` | Macro Language Idioms | PASS | 57.2 | 607.9 | sigma=2.5, min_area=18, gain=3.75, flags=1010, count=6 |
| 52 | `52_dialog_image_choice_ratio` | Multi-Channel & Ratio | PASS | 19.0 | 319.4 | num=acceptor_52.tif, den=donor_52.tif, center=1.9000, mean=0.929 |
| 53 | `53_file_stream_writer_tsv_export` | Macro Language Idioms | PASS | 27.2 | 247.9 | rows=5, lines=6, bytes=113, first=Cell_1 |
| 54 | `54_file_default_dir_and_sequence` | Z-Stack & Profiling | PASS | 28.8 | 1635.3 | slices=5, vox=11520, mean=397.7, dir_match=1 |
| 55 | `55_table_apply_macro_derived_metrics` | Nuclei & Cell Counting | PASS | 9.9 | 84.9 | rows=5, circ0=1.0000, snr0=11.0, circ4=0.5027, hdr=1 |
| 56 | `56_table_show_arrays_profiles` | Z-Stack & Profiling | PASS | 31.7 | 104.3 | rows=96, peakA=222.0@30, peakB=182.0@64 |
| 57 | `57_custom_lut_executer_calibration` | Calibration & Figure Prep | PASS | 6.1 | 305.7 | lut[0]=(0,0,255), lut[200]=(200,100,55), rgb[200]=(200,100,55) |
| 58 | `58_hyperstack_multichannel_zproj_ome` | Multi-Channel & Ratio | PASS | 364.3 | 441.6 | act=11000000, zproj_max=(2400,3000,3600), ome_dims=3x4x1 |
| 59 | `59_multiroi_mask_intensity_qc` | ROI Manager Batch | PASS | 43.8 | 168.6 | rois=6, outliers=1, qc_lines=7, bytes=129 |
| 60 | `60_full_headless_screening_pipeline` | Batch Folder Processing | PASS | 94.4 | 373.1 | plate=PLT01, fovs=4, nuclei=20, rows=4, tsv_lines=5 |
| 61 | `61_histogram_table_selection_qc` | Nuclei & Cell Counting | PASS | 83.6 | 1235.2 | rows=256, sel=(180,230)->(-1,-1), dim=759px, bright=634px |
| 62 | `62_nonblocking_dialog_cell_gating` | Macro Language Idioms | PASS | 37.7 | 325.1 | tag=CD45_High, cells=5, gated=4, sel=(0..2) |
| 63 | `63_stack_units_voxel_calibration` | Calibration & Figure Prep | PASS | 11.1 | 76.9 | vw=0.325, vd=1.50, fps=12.5, u2=nm|nm|µm|s|Intensity |
| 64 | `64_composite_avi_writer_roundtrip` | Multi-Channel & Ratio | PASS | 339.5 | 255.4 | re=48x48x4@24bit, ov=(255,255,0), png=5078B, jpg=8206B |
| 65 | `65_ij_rename_results_string_clipboard` | ROI Manager Batch | PASS | 29.4 | 133.4 | after_rename=0, final_rows=4, clip_lines=5, mean0=120.0 |
| 66 | `66_scale_conversions_16to8_pipeline` | Multi-Channel & Ratio | PASS | 10.1 | 178.9 | scaled=[0..255], clamped=[255..255] |
| 67 | `67_black_background_binary_morph` | Morphology & Filtering | PASS | 5.6 | 176.8 | bb_true_fg=164px, bb_false_fg=480px |
| 68 | `68_bicubic_resize_rotate_workflow` | Morphology & Filtering | PASS | 23.6 | 2018.3 | down=48x48, rot_std=(bic=32.648,bil=32.717) |
| 69 | `69_file_default_dir_error_redirect_batch` | Batch Folder Processing | PASS | 60.3 | 238.6 | processed=3, objects=18, dir_ok=1, csv=1 |
| 70 | `70_zstack_units_profile_table_clip` | Z-Stack & Profiling | PASS | 53.6 | 164.3 | rows=6, peak_z=4, sel=(2,4), clip=1 |
| 71 | `71_overlay_r2_properties_labels_copy` | Calibration & Figure Prep | PASS | 10.3 | 246.9 | ov=2, bd=24, stroke_g=255 |
| 72 | `72_overlay_options_hide_show_apply` | Calibration & Figure Prep | PASS | 12.2 | 133.5 | hide=0->1->0, nr=2, m=(172.7,210.9), fill=17.5 |
| 73 | `73_overlay_rotate_and_transform` | Morphology & Filtering | PASS | 8.9 | 602.1 | rot30=(19x17,sz=2), tr90_line=(34,10,34,50,sz=1) |
| 74 | `74_show_info_overlay_selectable_threads` | Macro Language Idioms | PASS | 31.3 | 74.8 | sel=1, non_sel_hid=1, threads=1, wins=3 |
| 75 | `75_autothreshold_particles_overlay_measure` | Nuclei & Cell Counting | PASS | 42.8 | 330.0 | ap=5, ov=5, ov_meas=5, mean_fluor=3000.0 |
| 76 | `76_avi_hyperstack_overlay_export` | Multi-Channel & Ratio | PASS | 296.2 | 261.8 | slices=5, bd=24, ov=(255,255,0), png=5636B, raw=38796B |
| 77 | `77_table_selection_histogram_show` | Nuclei & Cell Counting | PASS | 35.7 | 1232.3 | rows=256, sel=(160,240)->(-1,-1), hi=441px |
| 78 | `78_hyperstack_calibration_units_batch` | Calibration & Figure Prep | PASS | 41.7 | 1655.6 | pos=(2,2,3), ome=2x3x4, vw=0.25, vd=1.2 |
| 79 | `79_string_format_checksum_ij_utils` | Macro Language Idioms | PASS | 13.4 | 62.7 | fmt=Well_07_SNR=12.35, md5=46ce81e9, sha=2c33f49c, rem=2, v1=40 |
| 80 | `80_batch_folder_ome_tiff_overlay_qc` | Batch Folder Processing | PASS | 83.3 | 304.2 | fovs=3, cells=12, sorted=[3..5], csv=1 |
| 81 | `81_roimanager_styling_translate_zip` | ROI Manager Batch | PASS | 37.7 | 359.4 | reset=0, reopen=2, box=(32,20,16,16), m0=240.0, styled=1 |
| 82 | `82_tiff_single_slice_open_stack` | Z-Stack & Profiling | PASS | 86.9 | 118.7 | slices=(1,1), m2=800.0, m4=1600.0, ratio=2.000, pw=0.50 |
| 83 | `83_threshold_methods_list_auto_compare` | Nuclei & Cell Counting | PASS | 20.8 | 127.0 | methods=17, otsu=82, tri=14, yen=51 |
| 84 | `84_composite_getlut_setlut_channel_ramps` | Multi-Channel & Ratio | PASS | 297.1 | 411.9 | lut=256, ch1[200]=(0,100,200), c2=256, rgb_bd=24 |
| 85 | `85_rounded_make_rectangle_overlay_measure` | Calibration & Figure Prep | PASS | 19.4 | 351.5 | box=(10,10,40,30), arc=12, perim=140.0->129.70, ov=2 |
| 86 | `86_dialog_add_message_styled_workflow` | Macro Language Idioms | PASS | 30.2 | 221.6 | thr=120, fg_px=1489 |
| 87 | `87_getpixel_fractional_and_1arg_linear` | Morphology & Filtering | PASS | 27.3 | 41.0 | u8=(38,38,45.00), f32=(12.75,6.375) |
| 88 | `88_print_to_window_commands_report` | Macro Language Idioms | PASS | 1.3 | 36.2 | report=1, scratch_closed=1, gone=1 |
| 89 | `89_polyline_profile_and_measure_length` | Z-Stack & Profiling | PASS | 12.2 | 58.6 | len=48.0, n=48, mean=220.0, prof_min=220.0 |
| 90 | `90_batch_single_slice_roiset_qc_pipeline` | Batch Folder Processing | PASS | 51.7 | 165.2 | fovs=3, rois=2, m1=1000, m3=3000, csv=1 |
| 91 | `91_particle_analyzer_show_outputs_in_situ` | Nuclei & Cell Counting | PASS | 84.1 | 236.9 | circ=2, four=4, cm=16bit/max=2, outputs=1 |
| 92 | `92_roimanager_update_rename_sort_list_remove` | ROI Manager Batch | PASS | 15.8 | 93.5 | cnt=3, list=3, order=(Alpha_A..Zeta_B), bx0=28, m0=210.0 |
| 93 | `93_roimanager_draw_fill_label_flatten_multimeasure` | ROI Manager Batch | PASS | 16.8 | 158.9 | mm=3, m1=50, m2_s3=210, flat=24bit |
| 94 | `94_angle_polyline_measure_and_plot_profile` | Z-Stack & Profiling | PASS | 36.4 | 617.9 | ang=90.0, len=40.0, plot_n=40, wide_n=31, str_h=5 |
| 95 | `95_selection_geometry_wand_and_calibration_builtins` | Calibration & Figure Prep | PASS | 8.4 | 64.7 | act=1, type=4, box=16x16, scaled=10.0->20.0 |
| 96 | `96_macro_drawing_primitives_and_undo_snapshot` | Morphology & Filtering | PASS | 13.3 | 87.5 | draw=(200,200,200), reset=10.00, nan->-5.0 |
| 97 | `97_macro_string_math_random_metadata_builtins` | Macro Language Idioms | PASS | 16.0 | 99.8 | trim=PyFiji, ch=F, diff=60.0, saved=1, info=1 |
| 98 | `98_histogram_min_max_and_location_builtins` | Nuclei & Cell Counting | PASS | 56.4 | 162.5 | 8conn=1, 4conn=2, range=[0..255], h16=1024 |
| 99 | `99_multichannel_composite_straighten_profile` | Multi-Channel & Ratio | PASS | 277.1 | 98.5 | bd=16, ch=2, h=4, c1=400, c2=900, prof=29 |
| 100 | `100_batch_folder_b26_end_to_end_qc_milestone` | Batch Folder Processing | PASS | 45.0 | 243.2 | fovs=3, obj=9, rows=3, csv=1, id=1 |

- **Pass rate (01–100 baseline):** **100 / 100 (100%)**
- **Cumulative PyFiji runtime (01–100 baseline):** **9,730.4 ms** (~9.7 s total)
- **Max per-macro peak `tracemalloc` (01–100 baseline):** **2,018.9 KB** (~2.0 MB)

</details>

## Historical Python API & I/O timings (`v0.5.0`, 2026-12-07)

Measured display-free (`PySide6` never imported) on synthetic 2D/3D/5D microscopy buffers (`v0.5.0`, 2026-12-07):

| Benchmark | Operation | Wall (ms) | Throughput / Speedup | Peak RAM (KB) | Notes |
| --- | --- | ---: | --- | ---: | --- |
| `to_numpy_zero_copy` | `api.to_numpy(16x256x256 u16, copy=False)` | 0.00 | 190.6x faster vs copy (0.419 ms) | 0.1 | `shares_memory=True`, `view_peak=0.1 KB` (2048 KB buffer) |
| `tiff_virtual_stack_o1` | `open_image(50x256x256 u16, virtual=True)` + slice 25 | 9.77 | 37.0x lower peak RAM vs eager (12864 KB) | 347.8 | 50 slices (6400 KB on disk), `cached=2` slice |
| `labels_rois_roundtrip` | `labels_to_rois` + `rois_to_labels` (256x256, 25 objects) | 82.97 | 301.3 ROIs/s (round-trip) | 800.3 | 25/25 exact pixel-identical round-trip |
| `save_ome_tiff` | `api.save_ome_tiff(2x8x2x128x128 u16, 1.0 MiB)` | 6.40 | 156.33 MiB/s | 141.5 | 32 planes written (1030.1 KB on disk) |
| `run_batch_folder` | `run_batch_folder(10x 128x128 TIFF, threshold+mask+measure)` | 110.52 | 90.5 files/s | 590.4 | 10/10 succeeded |
| `colocalize` | `api.colocalize(128x128 dual-channel puncta + mask)` | 12.41 | 1.32 MPix/s | 837.5 | r=0.966, M1=1.000, M2=1.000 |
| `track_spots` | `api.track_spots(8x96x96 2D+T, 5 moving spots)` | 20.24 | 395.2 frames/s | 1278.1 | 5/5 full 8-frame tracks |
| `deconvolve_rl` | `api.deconvolve_rl(96x96, 11x11 PSF, 10 iters)` | 11.42 | 875.8 iters/s | 1050.9 | bead peak 37.2 -> 88.1 |
| `segment_nuclei` | `api.segment_nuclei(128x128 u16, 4 touching pairs)` | 55.78 | 0.29 MPix/s | 1773.1 | 8/8 nuclei separated |
| `stitch_grid` | `api.stitch_grid(2x2 tiles @ 80x80, 25% overlap)` | 20.27 | 197.3 tiles/s | 2163.4 | canvas=140x140, rms=0.000 |
| `morphology3d` | `api.erode_3d + analyze_morphology_3d (24x64x64, 4 blobs)` | 8.14 | 12.08 MVox/s | 3113.9 | 4 objects, eroded 3700 -> 2284 vox |
| `pipeline` | `api.run_pipeline(4-step YAML: open+shade+segment+save)` | 102.80 | 38.9 steps/s | 915.9 | 4 steps, 4 nuclei, TIFF saved |
| `optical_flow` | `api.optical_flow_pyramid + flow_kinematics (64x64, 3 levels)` | 19.68 | 0.21 MPix/s | 1134.0 | mean_speed=1.110, max_speed=2.393 |
| `smlm_localize` | `api.localize_emitters + render_superres (3x64x64 -> 128x128)` | 41.69 | 287.8 locs/s | 1294.6 | 12 emitters -> 128x128 SR, peak=1.58 |
| `kymograph_orientation` | `api.build_kymograph + structure_tensor_orientation (16x64x64)` | 8.28 | 1931.4 frames/s | 700.3 | kymo=16x53, max_coherency=1.000 |
| `volumes_3d` | `api.make_isotropic_3d + depth_coded_projection (8x64x64)` | 4.53 | 14.46 MVox/s | 2902.2 | iso=16x64x64 -> 64x64 RGB |
| `denoise_edof` | `api.bilateral_filter_2d + extended_depth_of_field (6x64x64)` | 12.74 | 1.93 MPix/s | 1172.8 | fused=64x64, z_range=[0.00, 5.00] |
| `timeseries` | `correct_bleaching + compute_dff + deconvolve_calcium_ar1` | 25.89 | 20083 samples/s | 1310.2 | bleach drift=0.00%, 4x120 AR(1) deconvolved |
| `pathology` | `unmix_stains + macenko + quantify_stain_hscore (128x128 RGB)` | 7.27 | 2.25 MPix/s | 2774.2 | H-score=150.0, 4 nuclei graded |
| `morphometry` | `local_thickness_3d + euler_characteristic + fractal_lacunarity (16x32x32)` | 18.63 | 0.88 MVox/s | 1770.8 | max_diam=12.17, chi=1, FD=1.36 |
| `classify` | `train_pixel_classifier + predict_pixel_labels (64x64, 15 trees)` | 33.07 | 123.8 kPix/s | 1092.2 | acc=0.962, trees=15, feats=6 |
| `fourier` | `destripe_fourier_2d + atrous_2d + compute_phasor (128x128 + 32x32x32)` | 8.67 | 5.67 MPix/s | 2532.6 | stripe_sd 17.7->3.2, g=0.433, s=0.449 |

- **Display-free (`PySide6` imported = `False`):** **22 / 22 passed** | Total wall time: **621.2 ms** (warmed; **755.7 ms** fresh process)

### Hot-path optimization timings (`v0.5.0`, 2026-12-07)

| Target | Before Wall (ms) | After Wall (ms) | Speedup | Notes |
| --- | ---: | ---: | ---: | --- |
| `labels_rois_roundtrip` (`api.py`) | 1171.37 | 82.97 (34.9 warmed) | 14.1x (33.6x warmed) | Tight bbox crop + `roi.set_location` + vectorized label bbox pass |
| `timeseries` (`deconvolve_calcium_ar1`) | 210.95 | 25.89 | 8.1x | BLAS Gram matrix (`T <= 1024`) + padded `rfft` (`T > 1024`) |
| `morphometry` (`local_thickness_3d` + `distance_transform_3d`) | 97.29 | 18.63 | 5.2x | Ball dominance pruning + cropped/vectorized 3D EDT (`4180.5 -> 1770.8 KB`) |
| **Combined 22-benchmark suite** | **2034.3** | **621.2** | **3.27x** | Fresh-process run: `688.8–755.7 ms` |

Pass `--scaling` for the 8/64/256-plane virtual-stack check (`planes_read=2` each), or run `--suite layerb2` (`4/4`) and `--suite layerb3` (`4/4`) for the additional Layer-B workflow rows.

## Historical unpatched ImageJ 1.54p oracle timings

The early baseline used vanilla `C:\Utility\Fiji.app\jars\ij-1.54p.jar` invoked via bundled Zulu JDK 8
`jjs.exe -J-Djava.awt.headless=true` with `Menus.pluginsTable` seeded via reflection from
`IJ_Props.txt` and core built-in commands.

| Macro | PyFiji (ms) | IJ1 in-JVM (ms) | Parity | Details |
| --- | ---: | ---: | --- | --- |
| `04_threshold_methods_compare` | 77.3 | 76.6 | MATCH | exact parity (4/4 metrics) |
| `09_zstack_focus_profile` | 16.9 | 14.7 | MATCH | exact parity (4/4 metrics) |
| `19_overlay_annotations_flatten` | 23.0 | 91.3 | MATCH | exact parity (4/4 metrics) |
| `20_morphology_open_close_clean` | 26.0 | 16.3 | MATCH | exact parity (3/3 metrics) |
| `23_array_stats_sort_rank` | 3.0 | 0.8 | MATCH | exact parity (6/6 metrics) |
| `24_string_parsing_filename_metadata` | 5.1 | 3.1 | MATCH | exact parity (6/6 metrics) |
| `27_autothreshold_getthreshold_suite` | 22.2 | 16.6 | MATCH | exact parity (11/11 metrics) |
| `28_binary_distance_skeleton_morph` | 87.0 | 26.1 | MATCH | exact parity (4/4 metrics) |
| `30_line_intensity_profile_fwhm` | 21.3 | 12.7 | MATCH | exact parity (6/6 metrics) |
| `32_stack_raw_histogram_percentiles` | 342.9 | 20.3 | MATCH | exact parity (6/6 metrics) |
| `34_oval_edit_draw_and_overlay_flatten` | 14.2 | 13.2 | MATCH | exact parity (8/8 metrics) |
| `39_cross_platform_path_parsing_b15` | 2.8 | 0.6 | MATCH | exact parity (10/10 metrics) |
| `40_bitdepth_array_peaks_list_math` | 6.3 | 2.4 | MATCH | exact parity (11/11 metrics) |

- **Pure-IJ1 headless subset parity:** **13 / 13 macros matched (83 / 83 numeric & string metrics exact)**
- **PyFiji subset runtime:** **641.1 ms**
- **Headless IJ1 in-JVM runtime:** **292.6 ms**
- **Headless IJ1 wall-clock (including JVM cold startup):** **1,305.3 ms**
- **Headless coverage advantage:** The remaining **87 / 100** macros run headless cleanly in PyFiji
  without any bytecode patcher, whereas vanilla `ij-1.54p.jar` under `-Djava.awt.headless=true`
  throws `java.awt.HeadlessException` when commands construct `GenericDialog`, `RoiManager`, or
  `TextWindow` (`Results` / `Table.create`), or use Fiji Layer-B extensions (`Auto Threshold`,
  `OME-TIFF...`).

The `13 / 13` table above is the earlier unpatched baseline, superseded by the frozen
Wave 45 unpatched run (2026-12-15, `0d7ef38d`): **14/14** macros matched exactly across **93/93** numeric and string metrics, with zero
tolerance-only matches or failures (**1,107.0 ms** Fijera vs **295.9 ms** IJ1 in-JVM, **1,283.5 ms**
including cold JVM). Reproduce that
comparison with `python benchmarks/macro_corpus.py --compare-fiji --no-mem --json unpatched.json`
using the bundled Nashorn and unpatched `ij-1.54p.jar` described above.

The v0.6.0 snapshot (2026-12-18, `ce9bf067`) recorded 1,110.1 ms for Fijera, 285.7 ms
for ImageJ in the JVM, and 1,221.6 ms for ImageJ including JVM startup. For these
wall-time comparisons, the JVM startup figure includes a cold launch. The Python
measurements exclude the corresponding interpreter cold-start latency.

## Headless Dual-Engine Conformance

[`ij_conformance.py`](ij_conformance.py) executes each selected macro in Fijera and uses
one headless ImageJ 1.54p JVM per reference run. Fijera-only macros are classified from
their source and skip the JVM by default. Results describe agreement with the patched
reference engine named `ij-1.54p+ij1-patcher-1.2.6` in the contract report.

### Reproduce the portable CI run

Install Fijera from the checkout with `python -m pip install -e .`. Use a Zulu JDK 8
with Nashorn `jjs` on `PATH`, as CI does, or pass `--jjs` with the full path to its
executable. The harness sets `-Djava.awt.headless=true` and uses a temporary JVM home.
`--fetch-jars` downloads `ij-1.54p.jar`, `ij1-patcher-1.2.6.jar` and
`javassist-3.30.2-GA.jar` from SciJava Maven. All three digests are checked at startup.

```bash
python benchmarks/ij_conformance.py --fetch-jars .ij-jars
python benchmarks/ij_conformance.py --jars-dir .ij-jars --core-only --canaries \
  --core-subset --out ij-core.json --contract-out ij-core-contract.json
PORTABLE_IDS="$(python -c 'import json, sys; m = json.load(open(sys.argv[1], encoding="utf-8")); print(",".join(m["extended_initial"] + m["stage_a"]))' benchmarks/ij_portable.json)"
python benchmarks/ij_conformance.py --jars-dir .ij-jars --core-only --workers 2 \
  --only "$PORTABLE_IDS" --out ij-conformance-portable-rows.json
```

`--core-only` selects the three-jar classpath; `--core-subset` or `--only <ids>` selects
the specs (a different flag family). `--core-subset` runs the ten built-in specs and
requires `MATCH_EXACT` on all ten. `--only` takes comma-separated spec IDs and rejects
unknown IDs. [`ij_portable.json`](ij_portable.json) lists **148 active portable specs**:
10 core, plus 138 `active_extended` (`extended_initial` + `stage_a`), derived from the
manifest rather than hand-copied. `stage_b_staged` is empty (0 staged), and 4 `excluded` specs stay
listed separately. The [CI workflow](../.github/workflows/ij-conformance.yml) asserts exact
matches and IDs for both selections (**148/148** exact matches required). A manual CI dispatch can use `--full` to run all 240
specs with the same three jars.

### Reproduce the full local-Fiji comparison

Use the same pinned core jars plus the additional jars from a local Fiji installation's
`jars/` and `plugins/` directories. Set `FIJI_DIR` to that installation and keep it
read-only. The frozen run used the `local-fiji-548-jars` classpath profile. The
following commands produce the two reports and annotate the saved raw report offline.

```bash
python benchmarks/ij_conformance.py --fiji-dir "$FIJI_DIR" --jars-dir .ij-jars \
  --canaries --full --workers 2 --release-date 2026-12-15 \
  --out ij-raw.json --contract-out ij-contract.json
python benchmarks/ij_conformance_diagnostics.py --raw ij-raw.json --json-out ij-diagnostics.json
```

`--keep-log` captures ImageJ stdout and its log in raw rows for investigation. The
full sweep reports every classification and validates the result contract. Its exit
status checks the requested canaries and contract validation. Read the rows for the
actual agreement and failures.

### Reference patches and grading

`LegacyInjector` from `ij1-patcher` patches ImageJ classes as they load. The harness
adds guarded Javassist patches and records their status in `===PATCH ...===`.

| Driver guard | Headless behavior |
| --- | --- |
| `fix_hgd` | `HeadlessGenericDialog.addCheckbox` skips null labels. |
| `fix_hgd_text` | Text areas use the macro options for `text1` and `text2`, with the dialog fields as defaults. |
| `fix_hgd_image` | `addImageChoice` and `getNextImage` resolve images from macro options. |
| `fix_hgd_nonblocking` | Option-driven `Dialog.createNonBlocking` uses the headless dialog factory. |
| `fix_hgd_dir_field` | `addDirectoryField` registers directory values as macro-option strings. |
| `fix_hgd_file_field` | `addFileField` registers file path values as macro-option strings. |
| `fix_batch_processor` | `BatchProcessor` skips headless AWT panels/buttons/`Choice` listener wiring, guards null field/text-area reads, and saves/restores caller `Interpreter` batch-mode image state around `runBatchMacro` (`bp=batch-processor-ok`). |
| `fix_results_window` | `Analyzer.displayResults` returns when there is no Results text panel, and `ResultsTable.show("Results")` adopts the system table. |
| `fix_headless_tables` | The titled-table registry supports showing, measuring, activating, renaming and closing tables, including macro lookup through `Functions.getRT`. |

The grader requires a clean driver protocol, successful patches, and clean engine
execution before awarding a match. A nonzero JVM exit, timeout, missing or malformed
driver marker, or failed patch produces `OTHER_ERROR`. The grader checks the ImageJ
error message, interpreter state, exception, stdout, stderr and log even when the JVM
exits successfully. Recognized headless window failures such as `RoiManager` and
`PlugInFrame`, and recognized unavailable commands or extensions, get their own
classifications. Agreement requires identical, nonempty metric key sets, valid
`METRIC` lines, consistent duplicates, and finite numbers. Three fatal canaries must
produce their expected ImageJ errors and abort before printing their sentinel metrics.
Two additional probes record behavior. See the
[output schemas and comparison rules](../docs/bench-contracts.md#imagej-conformance-outputs).

### Patched conformance snapshot (2026-12-27, `b2be2dfd`, `local-fiji-548-jars`)

After landing `fix_batch_processor` (`#159`) and `loci.plugins.` Bio-Formats extension
classification (`#44`, `#58`, `#78`), the local-Fiji 240-macro sweep records **154 exact
matches** and zero close matches (**154/161** comparable macros, **95.65%**, up from 153 / 160 =
95.63% at `v0.6.0`, Wave 37 144 / 151, Wave 27 120 / 127, Wave 19 117 / 124, Wave 11
111 / 117). The 154 exact matches represent **154/181** of the non-extension ceiling
and **154/240** of the full corpus. The seven comparable divergences have documented
upstream, JDK, or headless causes.

| Raw classification | Rows | Contract outcome |
| --- | ---: | --- |
| `MATCH_EXACT` | 154 | `pass` |
| `MATCH_CLOSE` | 0 | `pass` |
| `DIVERGENCE_BUG` | 7 | `wrong` |
| `HEADLESS_STILL_BLOCKED` | 1 | `blocked` |
| `LAYER_B_OR_FIJI_EXT` | 11 | `blocked` |
| `NOT_ARBITRABLE_FIJERA_EXT` | 59 | `blocked` |
| `OTHER_ERROR` | 8 | `error` |

The contract records 154 passes, 7 wrong, 71 blocked and 8 errors (`validate_result_report == []`),
with **5 / 5** canaries/probes (`3/3` fatal canaries + `2/2` probes) and **10 / 10** `CORE_SUBSET`
passing.

### Frozen v0.6.0 results (2026-12-18, SHA `ce9bf067`, `v0.6.0`)

The frozen Wave 45 snapshot (2026-12-15, SHA `0d7ef38d`, `v0.5.0`) recorded the same
local-Fiji headline, and the `v0.6.0` freeze re-measured it unchanged. The local-Fiji raw
report contained 240 rows, with **153 exact matches** and zero close
matches. The agreement rate among the 160 comparable rows was **153 / 160 (95.63%)**
(Wave 37 recorded 144 / 151, Wave 27 120 / 127, Wave 19 117 / 124, Wave 11 111 / 117).
The 153 exact matches represent **153/181** of the non-extension ceiling
and **153/240** of the full corpus. The seven comparable divergences have documented
upstream, JDK, or headless causes.

| Raw classification | Rows | Contract outcome |
| --- | ---: | --- |
| `MATCH_EXACT` | 153 | `pass` |
| `MATCH_CLOSE` | 0 | `pass` |
| `DIVERGENCE_BUG` | 7 | `wrong` |
| `HEADLESS_STILL_BLOCKED` | 2 | `blocked` |
| `LAYER_B_OR_FIJI_EXT` | 8 | `blocked` |
| `NOT_ARBITRABLE_FIJERA_EXT` | 59 | `blocked` |
| `OTHER_ERROR` | 11 | `error` |

The contract recorded 153 passes, 7 wrong, 69 blocked and 11 errors. The full local run
passed all three fatal canaries and recorded two probes (**5 / 5**).

Portable 3-jar CI (`ij_portable.json`): **148 / 148 `MATCH_EXACT`** (10 / 10 core plus
138 / 138 active extended, with 5 / 5 canaries and probes passing on the
`--canaries --core-subset` run). Spec `#39` (`39_cross_platform_path_parsing_b15`) is
excluded for Linux CI: `Functions.java:4407,4423-4424` calls `new File(path).getParent()`,
which returns `null` for Windows `\` paths on POSIX and throws a `NullPointerException`
(the 149 specs of the Wave 45 snapshot became 148).

#### Documented Non-Actionable Conformance Divergences & Headless Limits (Wave 21.6 Audit)

Each remaining divergence below was traced to its ImageJ 1.54p (or Fiji plugin) source
and none is a Fijera defect that can be fixed without guessing.

- **#64 / #76, encoder byte counts.** `AVI_Writer.java:534-537` writes frames through the
  JDK's `ImageIO` PNG and JPEG encoders, so `png_bytes` and `jpg_bytes` depend on the
  encoder implementation. Decoded pixels and `raw_bytes` are exact. Matching the counts
  would mean porting the JDK encoders bit for bit.
- **#64, `blend_r`.** Upstream headless ImageJ renders a stale composite. After earlier
  PNG and JPEG writes, `AVI_Writer.java:339` and `:438` leave the cached
  `CompositeImage.rgbImage` untouched, so frame 1 reuses the last frame's image. Fijera
  renders the correct frame.
- **#125, gel plot.** `GelAnalyzer.java:321-329` reads `IJ.getScreenSize()`, which is
  0x0 headless, and `new ByteProcessor(0, ...)` throws
  `IllegalArgumentException: Width (0)`. The same path needs `Toolbar.getInstance()` and
  an `ImageWindow`.
- **#134, `setTool` / `getToolName`.** `IJ.java:1693-1694` and `Toolbar.java:285`:
  `Toolbar.getInstance()` is `null` headless, so ImageJ throws a `NullPointerException`.
  The `call()` and `exec()` metrics match.
- **#48, Auto Threshold on 16-bit.** Fiji's external `Auto_Threshold-1.18.0.jar` plugin
  binarises the image directly, leaving `getThreshold == -1`, so the threshold metrics
  are not comparable.
- **#141, EXIF orientation.** `Opener.java:716-745` and `ImageInfo.java:106-118` delegate
  to an optional `Exif_Reader` plugin that is absent from this Fiji install, so ImageJ
  leaves the JPEG unrotated. Fijera rotates per the EXIF tag.
- **#142, compressed multi-page RGB48 TIFF.** An upstream ImageJ 1.54p bug at
  `Opener.java:871` (`if (info[i+1].compression>=FileInfo.LZW) skip = 0;`) assumes the
  next compressed strip follows the previous one and feeds intervening IFD bytes into
  `ImageReader.zipUncompress` (`DataFormatException`). Fijera decodes the true pixel
  values.
- **#150, `drawString` coverage.** `Concatenator` is exact. The 0.87 / 0.77 mean shift
  is GDI-hinted Arial against Liberation Sans glyph coverage
  ([ADR 0003](../docs/adr/0003-font-faces.md)).

The harness's `seedPluginsTable` strips a trailing `[shortcut]` from menu labels
conditionally, as `Menus.java:529-538` does, which is why specs such as #72 became
exact.

#### Wave 25.6 Round 2 Audit

- **#162, `#include` resolution.** `Editor.java:523-547` (`doInclude`) supports only a
  leading `#include` resolved relative to `Menus.getMacrosPath()`, with no `<global>`
  syntax (it errors at `:540`). The spec asserts Fijera's nested and local resolution
  extension.
- **#70, #74, #88, #123, headless window limits.** The real `TextWindow`,
  `HistogramWindow` and `Results` `TextPanel` cannot be constructed headless
  (`Functions.java:5079-5080` with `IJ.java:639-641`, `Functions.java:4933-4934`,
  `Functions.java:3697-3699`, `Functions.java:7300-7311`).
- **#165, `.mb4` custom format.** `Opener.java:413` (`openUsingHandleExtraFileTypes`)
  rejects `.mb4`, a Fijera-only test format.
- **#167, headless introspection.** `Functions.java:4908-4914` (`is("caps lock")`),
  `Functions.java:1654-1656` with `IJ.java:619-624` (`getInfo("log")`), and
  `Functions.java:1736-1740` (`getInfo("window.title")`) need a live ImageJ instance,
  a window or host keyboard state.
- **#107, now exact (Wave 26.1).** `Macro.java:99-100` clears the options on `""`, so
  `Options.java:169-197` opens a modal dialog. `" "` is the IJ1 macro-mode idiom for all
  checkboxes unchecked.

#### Wave 33–34 Round 3 Audit & Headless `RoiManager`

- **Headless `RoiManager` (`fix_roimanager`, Wave 33.1).** `RoiManager` extends
  `PlugInFrame` (`RoiManager.java:30`, `PlugInFrame.java:8`) and calls
  `super("ROI Manager")` in both constructors (`RoiManager.java:88`, `:107`), which throws
  in headless mode. A guarded Javassist allocation via `ReflectionFactory` on Zulu 8
  (`GraphicsEnvironment.isHeadless()`) bypasses only AWT peer construction while running
  the unmodified IJ1 1.54p `RoiManager` logic (+20 specs, 5 / 5 canaries PASS).
- **Corpus idioms (#81, #85, #119, #120, Wave 33.2).** #81 and #85 run under
  `setBatchMode(true)`, where `Opener.java:1042-1043` instructs callers to use
  `roiManager("Open", path)`. #119 and #120 add `File.makeDirectory(cropDir)` before
  `RoiManager.multiCrop` (`RoiManager.java:1380-1421` calls `IJ.saveAs` at
  `RoiManager.java:1405` without creating parent directories).
- **#90, honest headless NO-GO.** #90 calls `setBatchMode(false)` then
  `open(RoiSet_90.zip)`. `Opener.java:1045` runs a nested
  `IJ.runMacro("roiManager(\"Open\", ...)")`, where `Interpreter.java:103-104` calls
  `setBatchMode(true)` whenever `IJ.getInstance()==null`, loading the ROIs into an
  ephemeral batch-mode `RoiManager` (`Functions.java:3117-3118`) that is discarded on
  return. Left untouched.
- **#44, #58, #78, Bio-Formats `OME-TIFF...` (`loci.plugins.`).** In Wave 33–34 these
  were left as `OTHER_ERROR` because `Opener.java:168` (`IJ.error("Opener", msg)` /
  `Macro.abort`) reported `File not found` on the downstream reload; in `local-fiji-548-jars`
  the upstream failure is `NullPointerException` in `loci.plugins.out.Exporter.run`
  (`Exporter.java:332`), so `ij_conformance.py` now classifies `loci.plugins.` Bio-Formats
  failures on `fiji_compatible=False` specs as `LAYER_B_OR_FIJI_EXT` (matching `--core-only`'s
  `Unrecognized command: "OME-TIFF..."`).
- **Newly unblocked `OTHER_ERROR` rows (#65, #140, #94, #160).** Unblocking `RoiManager`
  revealed deeper limits in #65 and #140 (`Functions.copyResults` headless clipboard,
  alongside #70 from Wave 25.6), #94 (`Functions.getResult` after headless plot/measure)
  and #160 (`DataFormatException` on a compressed multi-page TIFF, the same upstream
  `Opener.java:871` class as #142). The remaining 6 `HEADLESS_STILL_BLOCKED` specs are
  #61, #77, #133, #143, #144 and #159.

#### Wave 38–39 Round 4 Audit & Headless Bridges

- **Headless clipboard (`fix_headless_clipboard`, #65, #70, #133, #140, Wave 38.1).**
  `Functions.java:5059-5075` calls `Toolkit.getSystemClipboard` (throwing
  `HeadlessException`), and `Functions.java:5077-5085` (`copyResults`) rejects headless
  tables because `IJ.isResultsWindow()` checks `textPanel != null` (`IJ.java:639-641`).
  A guarded in-memory per-JVM clipboard plus a `TextPanel.copySelection` / `copyAll`
  transcription (`TextPanel.java:768-828`) over `_headlessTables.get("Results")` makes all
  4 exact.
- **`Analyzer`-scoped `isResultsWindow()` (#94, Wave 38.1).** `Analyzer.java:430`
  (`measureAngle`) and `Analyzer.java:449-450` (`measureLength`) call `reset()` when
  `!IJ.isResultsWindow()`, wiping row 0. Scoping the `ExprEditor` rewrite strictly to
  `Analyzer` preserves `MeasurementsWriter.java:21-26` (keeping #160 `csv_ok=1` intact).
- **Headless `HistogramWindow` shell and `Histogram.showDialog` guard (#77, #123, #61,
  Wave 38.1–38.2).** `HistogramPlot.java:371` constructs `HistogramWindow`
  (`HistogramWindow.java:57`), which fails headless, and `Histogram.java:131` dereferences
  null `GenericDialog.getCheckboxes()`. A `ReflectionFactory` shell copies the
  `HistogramWindow.java:59-65` fields, wires the unmodified `HistogramWindow.java:526-529`
  (`showList()`) from `Functions.tableList`, and null-guards `Histogram.java:131`,
  unblocking #77, #123 and #61. Spec #61 also corrected `Table.list();` to `Table.list;`
  per `Functions.java:7300-7313`, which never calls `interp.getParens()`.
- **Headless `LUT_Editor` null-`Button` guard (#144, Wave 38.1).** `LUT_Editor.java:44`
  calls `new Button` headless; null-guarding `Button` creation, `addActionListener` and
  `Container.add` inside `LUT_Editor.run` runs the unmodified `ColorPanel` and `applyLUT`.
- **Remaining honest NO-GOs (#88, #143; #159 resolved in post-`v0.6.0`).** #88 requires a full
  `TextWindow` (`TextWindow.java:53-112`) / `TextPanel` (`TextPanel.java:67-96`) line model
  for `Functions.java:3697-3750` (`printToWindow`: `WindowManager.getFrame` at `:3697-3699`
  and `TextPanel` AWT peers `Scrollbar`/`PopupMenu`/`TextCanvas`); #143
  (`ColorThresholder.java:90` to `PlugInFrame.java:13`) would be a vacuous shell running no
  thresholding logic. (Wave 38–39 earlier attributed #159 to `Interpreter.java:103-104`, which
  only applies to `IJ.runMacro` as in #90; `#159` actually blocked at
  `BatchProcessor.addPanels(BatchProcessor.java:286)` `new Button("Output...")` and used
  `Interpreter.runBatchMacro` at `BatchProcessor.java:249` / `Interpreter.java:195-204`, whose
  `Interpreter.finishUp()` at `:2068-2074` cleared static `imageTable`. Both are now bridged
  by `fix_batch_processor`, making `#159` `MATCH_EXACT`.)
- **Post-`v0.6.0` remaining non-`MATCH_EXACT` counts (local Fiji 548 jars):**
  `7 DIVERGENCE_BUG` (`#48`, `#64`, `#74`, `#76`, `#141`, `#150`, `#167`),
  `1 HEADLESS_STILL_BLOCKED` (`#143`),
  `11 LAYER_B_OR_FIJI_EXT` (`#44`, `#58`, `#78`, `#152`, `#161`, `#163`, `#164`, `#168`, `#175`, `#176`, `#180`),
  `59 NOT_ARBITRABLE_FIJERA_EXT`, and
  `8 OTHER_ERROR` (`#88`, `#90`, `#125`, `#134`, `#142`, `#160`, `#162`, `#165` — keeping `#165` `.mb4` Python `register_extra_reader` as `OTHER_ERROR` per `Opener.java:413` and `ij_conformance_diagnostics.py`).

The same freeze recorded **240 / 240 regression macros**, **50 / 50 display-free
scripts** (`display_free: true`), **22 / 22 display-free API benchmarks** (plus the opt-in
`--scaling` virtual-stack check, which reads 2 planes at 8, 64 and 256, and the separate
`--suite layerb2` `4/4` and `--suite layerb3` `4/4` suites), **248 passing
workflow steps out of 252 total** (one deliberate refusal, one needs-network step and two
ungraded steps; validated by `workflows/validate_scoreboard.py`), **17 / 17 public CI
audit gates** (`--templates-set public`) and **21 Layer-B analytical suites**.

### Build the reproducibility manifest

Produce the remaining public reports from the repository root. Use the full commit SHA
of the checkout that produced the evidence. Supply the observed classpath profile
as `CLASSPATH_PROFILE` (`local-fiji-548-jars` for the frozen evidence).

```bash
python workflows/run.py --out-dir validation-workflows
python benchmarks/macro_corpus.py --no-mem --json macros.json
python benchmarks/python_script_corpus.py --out scripts.json
python benchmarks/api_bench.py --suite all --json api.json
python benchmarks/api_bench.py --scaling
python -m benchmarks.fijera_bench.runner --mode ci-audit --templates-set public --out ci-audit.json
python benchmarks/reproduce_validation.py \
  --workflows validation-workflows/scoreboard.json --macros macros.json \
  --scripts scripts.json --api api.json --ci-audit ci-audit.json \
  --conformance-raw ij-raw.json --conformance-contract ij-contract.json \
  --source-sha "$(git rev-parse HEAD)" --classpath-profile "$CLASSPATH_PROFILE" \
  --abs-tol 0.001 --rel-tol 0.01 --out manifest.json
```

The validator reads the saved JSON offline, checks counts and the correspondence
between conformance rows, and records SHA-256 digests of the input files. See the
[manifest fields](../docs/bench-contracts.md#reproducibility-manifest).

## Extra Layer-B Rows (`benchmarks/api_bench.py --suite layerb2` & `--suite layerb3`)

`--suite layerb2` and `--suite layerb3` are separate, display-free suites of four extra Layer-B
rows each. Neither is part of `default`, `all`, `core` or `bioimaging`, whose 22-row counts do
not change. Each payload sets `suite` (`"layerb2"` or `"layerb3"`) and has no
`bioimaging_benchmarks` key.

### `--suite layerb2` (`4/4`)

| Row | Entry point(s) |
| --- | --- |
| `filaments` | `api.trace_filament` on a 64x64 diagonal ridge |
| `registration` | `api.register_rigid_stack` on a 3x48x48 stack, angles -4 to 4 step 2 |
| `spectral` | `api.unmix_spectral` (NNLS), 3 channels to 2 fluorophores |
| `profiling` | `api.radial_profile` + `api.azimuthal_profile` on a 64x64 Gaussian |

### `--suite layerb3` (`4/4`)

| Row | Entry point(s) |
| --- | --- |
| `hyperstack_ops` | `api.split_channels`, `api.merge_channels`, `api.slice_hyperstack`, `api.project_hyperstack` |
| `ome_zarr_display_roundtrip` | `api.set_channel_display`, `api.save_ome_zarr`, `api.inspect_metadata`, `api.open_image(..., level=...)` |
| `roi_multichannel_quant` | `api.measure_rois` across multi-channel stacks |
| `line_profile_montage` | `api.line_profile`, `api.render_composite_rgb`, `api.build_channel_montage` |

```bash
python benchmarks/api_bench.py --suite layerb2 --json
python benchmarks/api_bench.py --suite layerb3 --json
```

## IJ1 Macro Engine Bugs Fixed From This Corpus

Probing these macro idioms against headless ImageJ 1.54p uncovered two genuine Windows/POSIX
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

### Resolved in Batch 17 (Now Exercised in Macros 28, 30, 40)

- ~~`getProfile()` array built-in (`Functions.java:296, 1505-1517`, `mc.GET_PROFILE`)~~ — **implemented in Batch 17 (`B17-1`)** (`BUILT_IDS` = 119 in `functions.py`), supporting `LINE`, `POLYLINE`/`FREELINE` (`ProfilePlot.getIrregularProfile`, `ProfilePlot.java:249-295`), and `RECTANGLE` ROIs; verified in macro 30 (6/6 exact parity against headless IJ1 1.54p).
- ~~`Binary.outline` + `setSnapshotCopyMode(true)` under `Prefs.blackBackground=true` (`Binary.java:122,163-167`, `ByteProcessor.java:401-410`, `BinaryProcessor.java:27`)~~ — **fixed in Batch 17 (`B17-1`)** in `src/pyfiji/ij1/binary.py`; verified in macro 28 (`outline_px=260`, 4/4 exact parity against headless IJ1 1.54p).
- ~~One-argument `setColor(value)` numeric overload (`Functions.java:794-817`)~~ — **implemented in Batch 17 (`B17-1`)** in `src/pyfiji/ij1/functions.py` (with 8-/16-bit range checks, signed-16-bit `+32768` offset, 32-bit float / RGB values, and per-image `fillColorSet` latching for `run("Fill")`); verified in macro 40 (`fill16=1000`, `fill32=12.5`, 11/11 exact parity against headless IJ1 1.54p).

### Remaining Gaps & IJ1 Quirks (For Future Briefs)

1. **Antialiased `OvalRoi` `Overlay` `Flatten` (`raster_painter.py`):** `makeOval` + `Edit > Draw` and crisp `KEY_ANTIALIASING=OFF` `RasterPainter.draw_oval`/`fill_oval` match IJ1 byte-for-byte, whereas `Overlay.addSelection` leaves `Roi.anti_alias=True` (IJ1 default), which `RasterPainter` intentionally refuses per `docs/wayfinder/flatten-reference.tsv` (14 blended edge colors under Java2D `KEY_ANTIALIASING=ON`).
