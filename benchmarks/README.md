# PyFiji Real-World ImageJ (`.ijm`) Macro Corpus & Benchmarks

`benchmarks/macro_corpus.py` exercises **60 realistic community bioimaging macros** written in
ImageJ's macro language (`.ijm`) against deterministically generated synthetic microscopy images
in temporary directories (no binary fixtures committed, no GUI windows opened, isolated prefs).
`benchmarks/api_bench.py` complements the macro corpus with a pure display-free (zero `PySide6`)
Python API & I/O benchmark suite covering `to_numpy`, `TiffVirtualStack`, `labels_to_rois` /
`rois_to_labels`, `save_ome_tiff`, and `run_batch_folder`.

## Coverage (8 Bioimaging Categories, 60 Macros)

1. **Nuclei & Cell Counting (01–04, 26–27, 48, 55):** `Subtract Background...`, `Gaussian Blur...`,
   `setAutoThreshold` (`Otsu`, `Triangle`, `Huang`, `Li`, `Moments`, `Yen`), `Auto Threshold`
   (`Default`, `Otsu`, `Moments`, `Yen`, `Triangle`, `MinError`), `getThreshold`,
   `bitDepth`, `Convert to Mask`, `Fill Holes`, `Watershed`, `Set Measurements...` (including
   `redirect=<image>` mask-to-fluorescence quantification), `Analyze Particles...`, `Measure`,
   `Find Maxima...`, `nResults` & `getResult`, `Table.applyMacro` derived circularity/SNR, and
   `Table.saveColumnHeaders`.
2. **Multi-Channel & Ratio (05–07, 29, 41–42, 46, 52, 58):** `Split Channels`, `Measure`, 32-bit
   `Image Calculator...` FRET acceptor/donor division & binary `AND` colocalization (Manders M1/M2
   & Jaccard), `Dialog.addImageChoice` / `getImageChoice` ratiometric selection, 16-bit to 32-bit
   illumination flat-field correction (`Divide...`, `Multiply...`, `Image Calculator... Divide create 32-bit`),
   LUTs (`Green`, `Magenta`), `Merge Channels...`, `Make Composite`, `Stack.setDimensions`,
   `Stack.setDisplayMode` / `Stack.getDisplayMode`, `Stack.setActiveChannels` / `Stack.getActiveChannels` /
   `Stack.toggleChannel`, per-channel `Duplicate...` + `Z Project...` + `OME-TIFF...` round-trip, and `Stack to RGB`.
3. **Z-Stack & Profiling (08–10, 30–33, 43, 47, 54, 56):** `Z Project...` (`Max Intensity`, `Average Intensity`,
   `Sum Slices`, `Standard Deviation`, `Median`), `nSlices` / `setSlice` / `getStatistics`
   focus-sweep profiling, `File.setDefaultDir` / `File.getDefaultDir` / `File.openSequence` multi-TIFF
   sequence loading, `Stack.swap`, `Stack.getStatistics`, line intensity profiling (`makeLine`,
   native `getProfile()`, `Table.showArrays` multi-channel profile publishing, kymograph matrix
   assembly, `Array.getStatistics`, `getValue("Length")`),
   16-bit stack combined histogram & percentiles via `getRawStatistics`, contiguous & non-contiguous
   `Make Substack...`, and `Make Montage...` (full-scale & scaled bordered grids).
4. **ROI Manager Batch (11–13, 37, 59):** `roiManager("Reset")`, `roiManager("Add")`,
   `roiManager("Count")`, `roiManager("Select", i)`, `roiManager("Measure")`,
   `roiManager("Save", ...)` zip export, particle-to-channel ROI transfer
   (`Analyze Particles... add`), `Table.applyMacro` outlier flagging + `File.open` QC summary, and
   combined `Overlay.measure` + `RoiManager` multi-compartment summary aggregation.
5. **Batch Folder Processing (14–16, 38, 45, 50, 60):** `setBatchMode(true)`, `getFileList`, `endsWith`,
   `open`, `File.openSequence`, `File.makeDirectory`, `File.exists`, `saveAs("Tiff", ...)`,
   `saveAs("Results", ...)`, `saveAs("PNG", ...)`, `Images to Stack`, `Dialog.create` / `addString` /
   `addChoice` / `addCheckbox` / `addRadioButtonGroup` / `show` parameterized sub-macro execution (`Run...`),
   `Table.create` / `Table.set` / `Table.sort` / `Table.renameColumn` / `Table.deleteColumn` /
   `Table.getColumn` / `Table.columnExists` / `Table.save`, `File.open`/`File.close` TSV reporting,
   and `File.saveString` JSON QC reports.
6. **Calibration & Figure Prep (17–19, 34, 44, 57):** `Properties...`, `Set Scale...`, `getPixelSize`,
   `getVoxelSize`, calibrated 4D `OME-TIFF...` (`Deflate`) export & `open()` round-trip,
   `Fire` LUT, custom `.lut` loading via `Executer` / `LutLoader` (`run("LUT... ", "path=...")`,
   `getLut`, `saveAs("LUT", ...)`), `RGB Color`, `Scale Bar...`, `makeOval` crisp `Edit > Draw` (exact IJ1 perimeter
   pixels), `Overlay.addSelection`, `Overlay.size`, `Overlay.getType`, `Overlay.indexAt`,
   `Overlay.getBounds`, `Overlay.remove`, `Flatten`, `saveAs("PNG", ...)`.
7. **Morphology & Filtering (20–22, 28, 35–36, 49):** `Open`, `Close-`, `Dilate`, `Erode`,
   `Fill Holes`, `Distance Map` (EDM), `Ultimate Points`, `Watershed`, `Voronoi`, `Skeletonize`,
   `Outline`, `Median...`, `Unsharp Mask...`, `Find Edges`, 32-bit custom `Convolve...` kernels
   (normalized sharpening & zero-sum Laplacian), `RankFilters` (`Mean...`, `Variance...`,
   `Maximum...` − `Minimum...` Beucher gradient), `Duplicate...`, `Crop`, `Flip Vertically`,
   `Rotate 90 Degrees Left`, `Rotate... `, `Scale...`.
8. **Macro Language Idioms (23–25, 39–40, 51, 53):** `Array.sort`, `Array.getStatistics`, `Array.slice`,
   `Array.concat`, `Array.reverse`, `Array.getSequence`, `Array.findMaxima`, `Array.rankPositions`,
   `Array.filter`, `split`, `replace`, `substring`, `lastIndexOf`, `String.pad`, `String.join`,
   `Dialog.addNumber` (2-arg & 5-arg) / `addSlider` / `addCheckboxGroup` / `addToSameRow`,
   `File.open` / `print(f, ...)` / `File.close` / `File.openAsRawString`, `File.saveString`,
   `File.length`, `File.getDirectory`, `File.getParent`, `File.getName`,
   `File.getNameWithoutExtension`, `bitDepth()`, 1-arg `setColor(value)` + `Fill`, `List.*`,
   `Math.constrain` / `Math.map` / `Math.log10`, user-defined functions & recursion, `getPixel`,
   `Table.create` / `Table.set` / `Table.get`.

## Reproducing

Run these from the repository root with the virtual environment active. (Inside a
`git worktree`, also point `PYTHONPATH` at the worktree's `src/` — see
[`CONTRIBUTING.md`](../CONTRIBUTING.md).)

Run the full 60-macro PyFiji benchmark:

```bash
python benchmarks/macro_corpus.py
```

Run the pure display-free Python API & I/O benchmark suite (Markdown table or JSON):

```bash
python benchmarks/api_bench.py
python benchmarks/api_bench.py --json
```

Run with matched headless ImageJ 1.54p (`jjs -J-Djava.awt.headless=true` against
`C:\Utility\Fiji.app\jars\ij-1.54p.jar`) numeric parity & timing comparison:

```bash
python benchmarks/macro_corpus.py --compare-fiji
```

Run the fast CI pytest suite (no `jjs`, no tracemalloc second pass, completes in ~5 s):

```bash
python -m pytest -q -p no:cacheprovider tests/test_macro_corpus.py
```

## Measured Results (2026-11-26, Windows 11, Python 3.10 + NumPy/Pillow/tifffile)

Wall-clock time is measured in pass 1 without `tracemalloc` overhead; peak Python heap memory
(`tracemalloc.get_traced_memory()[1]`) is measured in an isolated second pass.

| # | Macro | Category | Status | Wall (ms) | Peak RAM (KB) | Summary |
| --- | --- | --- | --- | ---: | ---: | --- |
| 01 | `01_nuclei_watershed_count` | Nuclei & Cell Counting | PASS | 417.3 | 1366.4 | count=15, mean_area=240.1, mean_circ=0.896 |
| 02 | `02_spot_counting_find_maxima` | Nuclei & Cell Counting | PASS | 168.5 | 817.2 | spots=12, sbr=8.37 |
| 03 | `03_cell_morphometry_filter` | Nuclei & Cell Counting | PASS | 51.4 | 381.9 | count=5, round=5, feret=23.20, perim=72.67 |
| 04 | `04_threshold_methods_compare` | Nuclei & Cell Counting | PASS | 78.2 | 266.8 | methods=3, otsu=11.3%, tri=30.4%, huang=21.3% |
| 05 | `05_rgb_split_channel_means` | Multi-Channel & Ratio | PASS | 12.3 | 260.9 | R=37.62, G=41.82, B=14.95, R/G=0.900 |
| 06 | `06_fret_ratiometric_calc` | Multi-Channel & Ratio | PASS | 17.4 | 235.8 | center=1.7000, ratio_mean=1.610, ratio_max=1.700 |
| 07 | `07_multichannel_merge_composite` | Multi-Channel & Ratio | PASS | 154.4 | 589.2 | channels=2, composite=1, rgb_ch=1, saved=1 |
| 08 | `08_zstack_projections` | Z-Stack & Profiling | PASS | 140.7 | 685.2 | max=2723.8, avg=835.6, sum/avg=7.999 |
| 09 | `09_zstack_focus_profile` | Z-Stack & Profiling | PASS | 14.7 | 159.8 | best_slice=6/10, best_std=16.67, z_mean=22.05 |
| 10 | `10_substack_montage_summary` | Z-Stack & Profiling | PASS | 13.2 | 232.0 | sub_z=6, montage=192x128, saved=1 |
| 11 | `11_roimanager_grid_measure` | ROI Manager Batch | PASS | 17.5 | 80.2 | rois=9, rows=9, tile_mean=[46.2..196.2], after_reset=0 |
| 12 | `12_roimanager_particle_extract` | ROI Manager Batch | PASS | 28.7 | 151.7 | total=4, positive=2 |
| 13 | `13_roimanager_bg_subtract_roi` | ROI Manager Batch | PASS | 14.8 | 376.5 | bg=30.0, corr_avg=143.3, zip=1 |
| 14 | `14_batch_folder_segment_export` | Batch Folder Processing | PASS | 185.2 | 592.0 | processed=3, particles=25, masks=3, csvs=3 |
| 15 | `15_batch_qc_summary_table` | Batch Folder Processing | PASS | 25.6 | 105.8 | rows=4, avg_mean=64.72, csv=1 |
| 16 | `16_batch_crop_normalize_convert` | Batch Folder Processing | PASS | 486.2 | 377.8 | exported=3, all_exist=1, size=64x64 |
| 17 | `17_calibration_scalebar_figure` | Calibration & Figure Prep | PASS | 121.3 | 1209.6 | pw=0.25 µm, png=1, bar_changed=1 |
| 18 | `18_calibrated_particle_sizing` | Calibration & Figure Prep | PASS | 22.4 | 200.4 | count=2, area=49.81 um^2 (expected ~50.27) |
| 19 | `19_overlay_annotations_flatten` | Calibration & Figure Prep | PASS | 22.0 | 499.3 | overlay_size=3, flat=120x120, png=1 |
| 20 | `20_morphology_open_close_clean` | Morphology & Filtering | PASS | 26.8 | 501.0 | fg_raw=1919, fg_clean=1897, fg_final=1897 |
| 21 | `21_edge_enhance_unsharp_pipeline` | Morphology & Filtering | PASS | 80.4 | 1530.6 | med_std=51.61, usm_std=54.74, edge_mean=51.92 |
| 22 | `22_geometric_crop_rotate_flip` | Morphology & Filtering | PASS | 8.2 | 478.0 | crop=64x48, scaled=24x32, rot_mean=58.71 |
| 23 | `23_array_stats_sort_rank` | Macro Language Idioms | PASS | 2.5 | 33.5 | min=10, max=500, mean=101.25, trimmed=50.00 |
| 24 | `24_string_parsing_filename_metadata` | Macro Language Idioms | PASS | 4.7 | 80.1 | canonical='EXP04-B03-C02-Z007-T012', bytes=24, dir_parent='/exp/' |
| 25 | `25_recursion_functions_and_tables` | Macro Language Idioms | PASS | 8.8 | 99.0 | fact7=5040, gcd=6, diag_sum=360, table_size=10 |
| 26 | `26_redirect_mask_to_fluor_quant` | Nuclei & Cell Counting | PASS | 43.5 | 245.3 | bd=8/16, count=6, bright=4, mean_fluor=2750.0, direct=800.0 |
| 27 | `27_autothreshold_getthreshold_suite` | Nuclei & Cell Counting | PASS | 23.3 | 283.5 | bd=8, lo=[Tri=15,Li=32,Mom=83,Yen=53], fg%=[26.7,18.7,9.6,13.9] |
| 28 | `28_binary_distance_skeleton_morph` | Morphology & Filtering | PASS | 87.7 | 430.9 | filled_gain=16px, edm_max=9.00, skel_px=104, outline_px=260 |
| 29 | `29_flatfield_16bit_32bit_correction` | Multi-Channel & Ratio | PASS | 27.1 | 987.3 | bd=16->32, raw_ratio=1.466, corr_ratio=1.000, scaled_ctr=3199.9 |
| 30 | `30_line_intensity_profile_fwhm` | Z-Stack & Profiling | PASS | 22.2 | 68.2 | len=72.0, n=73, mean=57.75, peak=240.0@48.0, fwhm=10.00 |
| 31 | `31_zstack_stddev_median_project` | Z-Stack & Profiling | PASS | 15.0 | 497.5 | sd_bd=32, sd_blink=1264.9, sd_static=0.0, med_static=2200, med_blink=200 |
| 32 | `32_stack_raw_histogram_percentiles` | Z-Stack & Profiling | PASS | 353.2 | 287.0 | bd=16, slices=6, px=24576, p10=49, p50=97, p95=515 |
| 33 | `33_substack_montage_labeled_grid` | Z-Stack & Profiling | PASS | 24.8 | 195.3 | sub_z=6, montage=100x66, bd=8, pw=0.5, saved=1 |
| 34 | `34_oval_edit_draw_and_overlay_flatten` | Calibration & Figure Prep | PASS | 10.6 | 423.0 | drawn_px=100, ov_size=2, ov_type=1, hit=0, flat_bd=24, png=1 |
| 35 | `35_convolve_custom_kernel_laplacian` | Morphology & Filtering | PASS | 14.8 | 691.1 | bd=32, std=54.95->58.89, lap=[-34.3..87.5] |
| 36 | `36_rank_filters_variance_minmax` | Morphology & Filtering | PASS | 99.2 | 453.0 | mean_std=59.98, var_mean=104.5, grad_mean=43.08, grad_max=214 |
| 37 | `37_multi_roi_overlay_and_manager_summary` | ROI Manager Batch | PASS | 22.2 | 110.6 | ov=4, rm=4, avg=136.25, table=4, csv=1 |
| 38 | `38_table_sort_and_custom_csv_export` | Batch Folder Processing | PASS | 8.0 | 59.7 | rows=6, sorted=C04..C02, top3=245.0, csv=129B |
| 39 | `39_cross_platform_path_parsing_b15` | Macro Language Idioms | PASS | 2.8 | 32.3 | posix=plate_A02.ome.tif, win=ctrl_01, parents=exp01/Exp_02, dots=9,13 |
| 40 | `40_bitdepth_array_peaks_list_math` | Macro Language Idioms | PASS | 6.3 | 54.7 | depths=8,16,24,32, fill16=1000, fill32=12.5, peaks=3 (top=7), filt=2, list=2, map=50 |
| 41 | `41_hyperstack_dimensions_display_mode` | Multi-Channel & Ratio | PASS | 263.3 | 125.9 | dims=3x2x2, hyper=1, modes=composite->color->grayscale->composite |
| 42 | `42_hyperstack_active_channels_toggle` | Multi-Channel & Ratio | PASS | 18.8 | 201.3 | act=11100000->10100000->11100000, rgb_off=(200,0,100), rgb_on=(200,150,100) |
| 43 | `43_stack_swap_and_statistics` | Z-Stack & Profiling | PASS | 422.8 | 1658.3 | vox=18432, s1:234.2->1812.2, s5:1812.2->234.2, stack_mean=496.6 |
| 44 | `44_ome_tiff_hyperstack_roundtrip` | Calibration & Figure Prep | PASS | 56.2 | 1615.3 | dims=2x3x2, vox=(0.325,1.25 µm), mean=733.00, px=1332 |
| 45 | `45_dialog_parameterized_workflow` | Batch Folder Processing | PASS | 49.9 | 371.0 | sample=HeLa_DAPI, method=Otsu, fill=1, pol=Dark_BG, count=8 |
| 46 | `46_multichannel_colocalization_macro` | Multi-Channel & Ratio | PASS | 15.5 | 647.0 | c1=1268, c2=1268, ov=634, M1=0.500, M2=0.500, J=0.333 |
| 47 | `47_kymograph_reslice_profile` | Z-Stack & Profiling | PASS | 125.7 | 129.7 | frames=12, kymo=80x12, x=14->58, v=4.00 px/fr |
| 48 | `48_auto_threshold_batch_comparison` | Nuclei & Cell Counting | PASS | 32.2 | 511.0 | methods=6, lo=[520..11200], fg%=[11.3..65.1], otsu=13.3% |
| 49 | `49_watershed_distance_voronoi_analysis` | Morphology & Filtering | PASS | 673.3 | 1070.1 | edm=10.0, ult=8, ws=8, round=7, fluor=2104.4 |
| 50 | `50_end_to_end_assay_report` | Batch Folder Processing | PASS | 442.8 | 1700.1 | wells=3, nuclei=18, vox=27648, csv=1, json=141B |
| 51 | `51_dialog_numeric_slider_workflow` | Macro Language Idioms | PASS | 58.1 | 608.2 | sigma=2.5, min_area=18, gain=3.75, flags=1010, count=6 |
| 52 | `52_dialog_image_choice_ratio` | Multi-Channel & Ratio | PASS | 21.7 | 319.4 | num=acceptor_52.tif, den=donor_52.tif, center=1.9000, mean=0.929 |
| 53 | `53_file_stream_writer_tsv_export` | Macro Language Idioms | PASS | 29.0 | 247.9 | rows=5, lines=6, bytes=119, first=Cell_1 |
| 54 | `54_file_default_dir_and_sequence` | Z-Stack & Profiling | PASS | 36.9 | 1635.3 | slices=5, vox=11520, mean=397.7, dir_match=1 |
| 55 | `55_table_apply_macro_derived_metrics` | Nuclei & Cell Counting | PASS | 15.3 | 85.9 | rows=5, circ0=1.0000, snr0=11.0, circ4=0.5027, hdr=1 |
| 56 | `56_table_show_arrays_profiles` | Z-Stack & Profiling | PASS | 33.5 | 104.9 | rows=96, peakA=222.0@30, peakB=182.0@64 |
| 57 | `57_custom_lut_executer_calibration` | Calibration & Figure Prep | PASS | 6.9 | 304.6 | lut[0]=(0,0,255), lut[200]=(200,100,55), rgb[200]=(200,100,55) |
| 58 | `58_hyperstack_multichannel_zproj_ome` | Multi-Channel & Ratio | PASS | 373.4 | 441.4 | act=11000000, zproj_max=(2400,3000,3600), ome_dims=3x4x1 |
| 59 | `59_multiroi_mask_intensity_qc` | ROI Manager Batch | PASS | 53.7 | 168.0 | rois=6, outliers=1, qc_lines=7, bytes=129 |
| 60 | `60_full_headless_screening_pipeline` | Batch Folder Processing | PASS | 101.0 | 376.4 | plate=PLT01, fovs=4, nuclei=20, rows=4, tsv_lines=5 |

- **Pass rate:** **60 / 60 (100%)**
- **Cumulative PyFiji runtime (all 60 macros):** **5,713.8 ms** (~5.7 s total)
- **Max per-macro peak `tracemalloc`:** **1,700.1 KB** (~1.7 MB)

## Python API & I/O Benchmarks (`benchmarks/api_bench.py`)

Measured display-free (`PySide6` never imported) on synthetic 2D/3D/5D microscopy buffers:

| Benchmark | Operation | Wall (ms) | Throughput / Speedup | Peak RAM (KB) | Notes |
| --- | --- | ---: | --- | ---: | --- |
| `to_numpy_zero_copy` | `api.to_numpy(16x256x256 u16, copy=False)` | 0.00 | 222.9x faster vs copy (0.499 ms) | 0.1 | `shares_memory=True`, `view_peak=0.1 KB` (2048 KB buffer) |
| `tiff_virtual_stack_o1` | `open_image(50x256x256 u16, virtual=True)` + slice 25 | 9.84 | 37.4x lower peak RAM vs eager (12860 KB) | 343.6 | 50 slices (6400 KB on disk), `cached=2` slice |
| `labels_rois_roundtrip` | `labels_to_rois` + `rois_to_labels` (256x256, 25 objects) | 1137.01 | 22.0 ROIs/s (round-trip) | 653.6 | 25/25 exact pixel-identical round-trip |
| `save_ome_tiff` | `api.save_ome_tiff(2x8x2x128x128 u16, 1.0 MiB)` | 10.83 | 92.31 MiB/s | 120.3 | 32 planes written (1030.1 KB on disk) |
| `run_batch_folder` | `run_batch_folder(10x 128x128 TIFF, threshold+mask+measure)` | 131.87 | 75.8 files/s | 673.5 | 10/10 succeeded |

- **Display-free (`PySide6` imported = `False`):** **5 / 5 passed** | Total wall time: **1,289.6 ms**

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
| `28_binary_distance_skeleton_morph` | 87.0 | 26.1 | MATCH | exact parity (4/4 metrics) |
| `30_line_intensity_profile_fwhm` | 21.3 | 12.7 | MATCH | exact parity (6/6 metrics) |
| `32_stack_raw_histogram_percentiles` | 342.9 | 20.3 | MATCH | exact parity (6/6 metrics) |
| `34_oval_edit_draw_and_overlay_flatten` | 14.2 | 13.2 | MATCH | exact parity (8/8 metrics) |
| `39_cross_platform_path_parsing_b15` | 2.8 | 0.6 | MATCH | exact parity (10/10 metrics) |
| `40_bitdepth_array_peaks_list_math` | 6.3 | 2.4 | MATCH | exact parity (11/11 metrics) |

- **Pure-IJ1 headless subset parity:** **13 / 13 macros matched (83 / 83 numeric & string metrics exact)**
- **PyFiji subset runtime:** **641.1 ms**
- **Headless IJ1 in-JVM runtime:** **292.6 ms** (dominated by Python interpreter loop in macro 32's 4,200-step histogram accumulation)
- **Headless IJ1 wall-clock (including JVM cold startup):** **1,305.3 ms** (~2.0× slower end-to-end than PyFiji)
- **Headless coverage advantage:** The remaining **47 / 60** macros run headless cleanly in PyFiji
  without any bytecode patcher, whereas vanilla `ij-1.54p.jar` under `-Djava.awt.headless=true`
  throws `java.awt.HeadlessException` when commands construct `GenericDialog`, `RoiManager`, or
  `TextWindow` (`Results` / `Table.create`), or use Fiji Layer-B extensions (`Auto Threshold`,
  `OME-TIFF...`).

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

### Resolved in Batch 17 (Now Exercised in Macros 28, 30, 40)

- ~~`getProfile()` array built-in (`Functions.java:296, 1505-1517`, `mc.GET_PROFILE`)~~ — **implemented in Batch 17 (`B17-1`)** (`BUILT_IDS` = 119 in `functions.py`), supporting `LINE`, `POLYLINE`/`FREELINE` (`ProfilePlot.getIrregularProfile`, `ProfilePlot.java:249-295`), and `RECTANGLE` ROIs; verified in macro 30 (6/6 exact parity against headless IJ1 1.54p).
- ~~`Binary.outline` + `setSnapshotCopyMode(true)` under `Prefs.blackBackground=true` (`Binary.java:122,163-167`, `ByteProcessor.java:401-410`, `BinaryProcessor.java:27`)~~ — **fixed in Batch 17 (`B17-1`)** in `src/pyfiji/ij1/binary.py`; verified in macro 28 (`outline_px=260`, 4/4 exact parity against headless IJ1 1.54p).
- ~~One-argument `setColor(value)` numeric overload (`Functions.java:794-817`)~~ — **implemented in Batch 17 (`B17-1`)** in `src/pyfiji/ij1/functions.py` (with 8-/16-bit range checks, signed-16-bit `+32768` offset, 32-bit float / RGB values, and per-image `fillColorSet` latching for `run("Fill")`); verified in macro 40 (`fill16=1000`, `fill32=12.5`, 11/11 exact parity against headless IJ1 1.54p).

### Remaining Gaps & IJ1 Quirks (For Future Briefs)

1. **Antialiased `OvalRoi` `Overlay` `Flatten` (`raster_painter.py`):** `makeOval` + `Edit > Draw` and crisp `KEY_ANTIALIASING=OFF` `RasterPainter.draw_oval`/`fill_oval` match IJ1 byte-for-byte, whereas `Overlay.addSelection` leaves `Roi.anti_alias=True` (IJ1 default), which `RasterPainter` intentionally refuses per `docs/wayfinder/flatten-reference.tsv` (14 blended edge colors under Java2D `KEY_ANTIALIASING=ON`).
