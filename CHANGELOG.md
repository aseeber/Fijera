# Changelog

All notable changes to Fijera (formerly PyFiji) are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Pre-release engineering after `0.5.0` (Waves 13–64); the version stays `0.5.0`.

### Added

- **Conformance and CI:** `batch-gate` ledger with `pytest-completion.json`, `gate-verdict.json` and phase timings; shared `workflows/validate_scoreboard.py`; portable 3-jar CI conformance grown `17 -> 50 -> 108 -> 116 -> 117 -> 140 -> 149` `MATCH_EXACT` specs (`149/149`); Tier-1 CI matrix grown `153 -> 172 -> 200 -> 230 -> 238 -> 266 -> 280 -> 282 -> 293 -> 306 -> 319 -> 324 -> 334 -> 339 -> 344` files plus an isolated `formats-zarr` job (`zarr` 2 and 3); fail-closed worktree-known-red `check_sweep` reconciliation in `batch_gate_report.py`; guarded Javassist headless `RoiManager` support (`fix_roimanager`, `rm=headless-ok(n)`) in `benchmarks/ij_conformance.py`.
- **Headless conformance bridges and zero-Qt Layer-B contracts (Waves 38 and 44A):** Wave 38 added guarded headless bridges in `benchmarks/ij_conformance.py` (`fix_headless_clipboard`, an `Analyzer`-scoped `IJ.isResultsWindow()` rewrite, `fix_headless_histogram`, and `fix_lut_editor`). Wave 44A added two zero-Qt Layer-B contract suites, `tests/test_layer_b_io_contracts.py` and `tests/test_layer_b_workflow_contracts.py`, verified under `--noconftest` and `blockio`.
- **Formats, I/O and memory:** CZI and Zarr v2/v3 readers (`dimension_names`, atomic staging), RGB16 and grayscale PNG parity, numeric TIFF `int16` / `int32` / `uint32` / bilevel, JDK 8u322 ZIP64 parity retiring `ZipOutputStream` refusals (`83 -> 81` `NotTranscribed` defs), and a 2D-tiled `segmentation.py`.
- **Layer B, CLI and packaging:** analytical validation suites grown `12 -> 21`, batch safety and QC thumbnails, pipeline provenance, `--doctor` Zarr checks and `fijera._alias`, `fijera[...]` install hints, `python_script_corpus` memory pass and `api_bench --scaling`, wheel / one-folder / license checks.

### Changed

- Patched headless conformance `111 -> 117 -> 119 -> 120 -> 144 -> 153/240` `MATCH_EXACT` (`153/160` comparable, `95.63%`; `HEADLESS_STILL_BLOCKED` `35 -> 6 -> 2`, `OTHER_ERROR` `16 -> 11`) after `GenericDialog`, `ChannelArranger`, `AVI_Reader`, `ResultsTable` and `Calibrator` fixes, the macro `79` version decoupling, `Menus.java:529-538` conditional `[shortcut]` stripping in `seedPluginsTable`, and spec `107` passing a non-empty macro options string (`Macro.java:99-100`); `ij_conformance.py` now fails closed and runs in a headless containment. Wave 33's guarded headless `RoiManager` (`+20`) and honest corpus-idiom fixes (`#81, #85` `roiManager("Open", zipPath)` per `Opener.java:1042-1043`; `#119, #120` `File.makeDirectory(cropDir)` per `RoiManager.java:1380-1421`; `#90` left untouched as an honest headless NO-GO) followed.
- Wave 38's 4 guarded headless bridges (`fix_headless_clipboard`, `Analyzer`-scoped `IJ.isResultsWindow()`, `fix_headless_histogram`, `fix_lut_editor`) in `benchmarks/ij_conformance.py` lift `+8` specs (`#65, #70, #77, #94, #123, #133, #140, #144`), and the spec `#61` `Table.list;` fix per `Functions.java:7300-7313` adds `+1` (`144 -> 153/240`). `#88, #143, #159` stay honest NO-GOs.
- Unpatched oracle parity now covers `14/14` selected macros.
- **Performance and test hygiene:** viewport-clipped `_bresenham_clipped` in `src/pyfiji/raster_painter.py` with an RSS mock in `tests/test_memory_monitor.py` (`1,278 s -> ~1 s`); module-scoped live-tree fixtures across 6 slow tool test modules (`2,471 s -> ~575 s`, `-76.7%`, zero `check_clauses` regressions); and a refreshed `samples_survey.TRACKED_BYTES` headroom.
- **Performance (Waves 25–26):** `test_macro_corpus_b36..b41` summary tests scoped to their 20-macro slices (`~215 s -> ~33 s`); 3-file tool-test memoization Round 2 in `test_prose_pins`, `test_static_writers` and `test_claim_audit` (`175 s -> 69 s`, zero `check_clauses` regressions); and a uint8 copy fast path in `blitter.byte_blit` with a cached silhouette mask in `SurfacePlotter` (`245 s -> 110 s`, `-55%`, bit-exact `2,380/2,380`).
- **Performance (Waves 28–30):** `tools/port_barrier.py` integer-ID BFS (`--check` `342 s -> 19.5 s`); `BackgroundSubtracter` (`66.4 s -> 31.6 s`) and `ImageStatistics._short_statistics` (`test_contrast_enhancer` `73.4 s -> 4.9 s`); `test_gif_writer` (`30.0 s -> 6.5 s`); `test_shadows` (`30.4 s -> 0.6 s`); and Round 3 tool-test memoization (`test_range_citations`, `test_caution_numbers`, `test_interlaunch`, `test_bullet_citations`, `test_line_citations`) with zero `check_clauses` regressions. These are per-component measurements, not a Wave 37 Tier-2 total.
- **Test hygiene and clause burn-down (Waves 25–26):** `prefs_isolation` and `test_fiji_locks::test_compare_re_measures_the_jjs_arms_and_agrees` pruned from `worktree-known-red.txt` after passing in fresh worktrees, leaving `session_witness` as the only worktree-known-red `--check` tool; `check_clauses` debt burned down `241 -> 226` (`empty_cells 7 -> 1`, `recorded_defaults 9 -> 0`) with synthetic-fault tests.
- **Clause burn-down (Waves 31–32):** `check_clauses` `CLAUSE_DEBT` `226 -> 3` (223/223 remaining non-Fiji survivors across 7 tools burned down with zero edits to those 7 tools; only `empty_cells: 1` and `qt_origins: 2` live-Fiji remain).
- **Performance (Waves 40–41):** the Wave 37 measured Tier-2 `batch-gate` baseline is `3,188 s` total (`2,500 s` pytest; `-35.4%` against Wave 27's `4,934 s`; a Wave 37 figure, not the Wave 45 total below). Waves 40–41 per-component speedups: `SurfacePlotter` `test_surface_plotter` `112.6 s -> 69.5 s`, `BackgroundSubtracter` `30.6 s -> 23.9 s`, `check_clauses` `36.8 s -> 4.3 s`, `static_writers` `42.3 s -> 8.5 s`, `macro_fork` `33.1 s -> 26.9 s`, `line_citations` `43.9 s -> 30.2 s`, `join_keys` `55.6 s -> 37.9 s`, `find_maxima` `29.5 s -> 23.1 s`, `batch_gate_w13` `64.8 s -> 57.3 s`, with zero `check_clauses` regressions. These are per-component measurements.
- **Clause coverage (Wave 42, per-component):** `NO_TEST_FIRST` `21 -> 13` (8 pure-offline `--check` tools wired with injectable `findings()` seams and bare-stem synthetic-fault tests; `+43` clauses, `0` never, `47` swept tools, `CLAUSE_DEBT` held at `3`).
- **Clause burn-down (Wave 46):** `CLAUSE_DEBT` `3 -> 2`. The `tools/empty_cells.py:1978` tautology is fixed to `set(counts) - set(OUTCOMES)`, a synthetic-fault test is added in `tests/test_empty_cells.py`, and `CLAUSE_DEBT["empty_cells"]` drops `1 -> 0`. Zero non-Fiji `CLAUSE_DEBT` remains across all `47` swept tools; only `qt_origins: 2` live-Fiji survives (`226 -> 3 -> 2`).
- **Performance (Wave 45):** measured Tier-2 `batch-gate` total `2,767 s` (`46m07s`: `2,192 s` pytest, `1,475 s` exec across `18,465` tests, `438 s` `check_clauses` over `47` tools, `132 s` `check_sweep`, `5 s` `redaction_sweep`), `PASS_WITH_KNOWN_REDS` with `0` unexpected reds. That is `-13.2%` against Wave 37's `3,188 s` and `-43.9%` against Wave 27's `4,934 s`; merged on `main` at `89312bb7`.
- **Performance (Wave 48, per-component):** `tools/caution_numbers.py` exact windowed scan + `bisect` lookup (`--check` `15.0 s -> 1.62 s`, `test_caution_numbers` `24.08 s -> 3.58 s`); `tools/silent_arms.py` single-pass content-keyed AST cache (`--check` `11.86 s -> 2.83 s`, `test_silent_arms` `30.46 s -> 7.11 s`); `tests/test_mechanism_reach.py` module `tree` fixture reuse + canonical `SITES`/`READINGS`/`ENTRY_FALLBACK` value keying (`69.04 s -> 54.06 s`); and bit-exact `SurfacePlotter` direct silhouette composite / shared wireframe pen + vectorized `ByteProcessor.filter_edge` `BLUR_MORE` (`test_surface_plotter` `50.44 s -> 25.82 s`, `2,380/2,380` cells exact, `0` new `def`s), all with zero `check_clauses` regressions.
- **Performance (Wave 50, per-component & Tier-2 `batch-gate`):** `tools/line_citations.py` O(N) statement-container BFS + non-descending call scan (`--check` `25.34 s -> 5.31 s`, `test_line_citations` `23.67 s -> 19.03 s`); `tools/join_keys.py` zero-dict single-pass `_scan_cached` (`--check` `19.50 s -> 3.98 s`, `test_join_keys` `28.64 s -> 26.17 s`); `tools/prose_pins.py` content-keyed `_file_pins` + regex prefilter + `BinOp` eval guard (`--check` `8.70 s -> 4.37 s`, `test_prose_pins` `17.79 s -> 8.04 s`); and bit-exact `MaximumFinder` Python-list heights with precomputed `float32` thresholds, interior fast path, and small-level `_process_level` (`test_find_maxima` `23.34 s -> 11.08 s`, `0` new `def`s), all with zero `check_clauses` regressions. Tier-1 CI Stage 9 admitted 13 more zero-hazard `blockio`-verified files (`306 -> 319`). Measured Waves 50–51 Tier-2 `batch-gate` total `2,637 s` (`43m57s`: `2,128 s` pytest, `1,361 s` exec across `18,472` tests, `376 s` `check_clauses` over `47` tools, `128 s` `check_sweep`, `5 s` `redaction_sweep`), `PASS_WITH_KNOWN_REDS` with `0` unexpected reds (`-4.7%` against Wave 45's `2,767 s` and `-46.6%` against Wave 27's `4,934 s`; merged on `main` at `dfb51231`).
- **Performance (Wave 52, per-component):** `tools/port_barrier.py` reverse-BFS O(1) `verdict()` / pruned `walk()`, O(N) `_by_module` `transcribed_methods()`, and content-keyed `_parse_module_source` cache (`--check` `19.21 s -> 6.63 s` byte-identical, `test_port_barrier` `28.07 s -> 9.06 s`); `tools/bullet_citations.py` case-insensitive `"bullet"` prefilter + incremental line offsets (`--check` `21.7 s -> 1.65 s`, `test_bullet_citations` `9.23 s -> 2.07 s`); `tools/claim_audit.py` prefiltered whole-file triage + offset-bisect `_joined_spans` + cached `_module_defs` (`--check` `12.20 s -> 6.63 s`, `test_claim_audit` `11.26 s -> 7.15 s`); `tools/range_citations.py` `.java:` prefilter + compiled lexer `strip_java()` + vectorized `_line_index()` (`--check` `9.52 s -> 1.81 s` byte-identical, `test_range_citations` `3.51 s`); and `tools/macro_fork.py` cached `_self_calls_cached` + `_edges_on`/`_guard_walk` fast paths (`--check` `7.85 s -> 4.99 s` byte-identical, `test_macro_fork` `21.66 s -> 13.91 s`), all with zero `check_clauses` or `join_keys` regressions. Tier-1 CI Stage 10 admitted 5 remaining `< 4 s` zero-hazard `blockio`-verified files (`319 -> 324`).
- **Performance (Wave 54, per-component):** factored `_flush_leaked_qt_widgets` with a module-scoped autouse cleanup fixture in `tests/conftest.py` (preventing the `O(N^2)` `717 s` `pytest_unconfigure` teardown cliff while preserving session-scoped `command_thread._marshal` and `_connected_to`, tested in `tests/test_conftest_qt_cleanup.py`); added `DEFAULT_WORKERS = min(4, os.cpu_count() or 1)` + `--workers` parallel `ThreadPoolExecutor` execution to `tools/check_clauses.py` and `tools/check_sweep.py` (`check_sweep --workers 4` `72 s -> 24 s`, `0` non-time diffs across all 99 lines vs `--workers 1`, `check_clauses` `9/9/0` on both tools); optimized Layer-B `src/pyfiji/ext/reporting.py` (`make_qc_preview` on `4096x4096 uint16` `4.56 s -> 0.44-0.51 s`, bit-exact, `0` new `def`s, `port_barrier` `385/8941/81/8` exact); added `_scan_reads_of`/`_scan_cached` prefilters and TSV/git-show caches in `tools/join_keys.py` (`test_join_keys` `28.36 s -> 16.20 s`, byte-identical `--check`, `check_clauses` `22/22/0`); and trimmed pure-test static scans and fixture scope across `test_plugin_filter_flags` / `test_paste_controller` / `test_line_citations` (`43.2 s -> 17.98 s`, `check_clauses` `6/6/0`) and `test_cache_samples` / `test_duplicator` (`45.9 s -> 24.03 s`).
- **Final Tier-2 `batch-gate` (Waves 54–55, merged on `main` at `08c55c9f`):** `1,286 s` (`21m26s`: `1,162 s` pytest with `1.97 s` teardown/unconfigure down from `717.1 s` and `1,136.6 s` exec across `18,530` tests, `97 s` `check_clauses` over `47` tools, `21 s` `check_sweep`, `5 s` `redaction_sweep`; `PASS_WITH_KNOWN_REDS`, `0` unexpected reds; `-51.2%` against Waves 50–51's `2,637 s` and `-73.9%` against Wave 27's `4,934 s`).
- **Performance & clause coverage (Wave 56, per-component):** `tools/redaction_sweep.py` literal prefilter (`--check` `5.14 s -> 0.85 s`, `test_redaction` + `test_menu_census` `2.45 s`), `tools/cause_bounds.py` + `tools/interlaunch.py` vendored Java-tree/TSV caches (`30.8 s -> 21.72 s`, byte-identical `--check`), `tools/mechanism_reach.py` `walk`/`_walk` unguarded/unsealed key pruning + shared `_sealed_barrier` (`test_mechanism_reach` `37.0 s -> 26.57 s`, byte-identical `--check`), `tests/test_stitching_b39.py` separable Gaussian outer products (`8.98 s -> 2.82 s`), and `check_clauses` `NO_TEST_FIRST` **`13 -> 8`** (`47 -> 52` swept tools, `748` clauses / `746` firing, `CLAUSE_DEBT` held at `2`) via synthetic-fault bare-stem pairs for `affine_fit_survey` (`5/5/0`), `dialogpos_survey` (`4/4/0`), `install_drift` (`4/4/0`), `jar_plugins` (`4/4/0`), and `prefs_isolation` (`5/5/0`), bringing `check_clauses --workers 4` to `76.2 s`, `check_sweep --workers 4` to `17.9 s`, and `pins-check` to `77.0 s`.
- **Final Tier-2 `batch-gate` (Waves 56–57, merged on `main` at `91a22380`):** `1,242 s` (`20m42s`: `1,149 s` pytest with `1,099.1 s` exec across `18,576` tests and `0.64 s` teardown/finish/report, `74 s` `check_clauses` over `52` tools, `18 s` `check_sweep`, `1 s` `redaction_sweep`; `PASS_WITH_KNOWN_REDS`, `0` unexpected reds; `-3.4%` against Waves 54–55's `1,286 s`, `-52.9%` against Waves 50–51's `2,637 s`, and `-74.8%` against Wave 27's `4,934 s`).
- **Performance, clause coverage & Tier-1 CI Stage 11 (Wave 58, per-component):** bit-exact Layer-A speedups with `0` new `def`s and unchanged `port_barrier` census (`385/8941/81/8`): `gaussian_blur.convolve_lines` contiguous slices + `image_stack.set_voxels` block copy (`test_gaussian_blur_3d` `14.90 s -> 7.20 s`), `image_statistics._sum_16_bit_histograms` + `_median_long_array` (`test_stack_statistics` `8.23 s -> 1.92 s`), `background_subtracter` `filter3`/`shrink_image`/`roll_ball`/`make_interpolation_arrays` (`test_background_subtracter` `18.8 s -> 15.03 s`), and `java_random` LCG inlining (`test_salt_and_pepper` `8.91 s -> 6.95 s`); `tests/test_contrast_adjuster.py` `_call_sites` substring prefilter (`13.03 s -> 8.31 s`); `tools/zproject_survey.py` tagged `findings()` seam + offline `tests/test_zproject_survey.py` (`5/5/0`, `NO_TEST_FIRST` `8 -> 7`, `53` swept tools, `753` clauses / `751` firing, `CLAUSE_DEBT` held at `2`); and Tier-1 CI Stage 11 admitting `10` more `blockio`-verified pure-offline files (`324 -> 334`, `71 passed` offscreen and native).
- **Final Tier-2 `batch-gate` (Waves 58–59, merged on `main` at `ef2a11e9`):** `1,244 s` (`20m44s`: `1,142 s` pytest [`-7 s` vs Waves 56–57; `1,090.7 s` exec across `18,586` tests with `-30.0 s` across directly affected files, `0.67 s` teardown/finish/report], `83 s` `check_clauses` over `53` tools / `753` clauses / `751` firing / `NO_TEST_FIRST=7` / `CLAUSE_DEBT=2`, `18 s` `check_sweep`, `1 s` `redaction_sweep`; `PASS_WITH_KNOWN_REDS`, `0` unexpected reds; `-74.8%` against Wave 27's `4,934 s`, `-52.8%` against Waves 50–51's `2,637 s`, and `-3.3%` against Waves 54–55's `1,286 s`).
- **Performance, clause coverage & Tier-1 CI Stage 12 (Wave 60, per-component):** bit-exact Layer-A speedups with `0` new `def`s and unchanged `port_barrier` census (`385/8941/81/8`): `prefs.parse_properties` bounded LRU cache + `_unescape` fast path (`tests/test_prefs_parse_cache.py` `12 passed`), `auto_thresholder` (`intermodes`/`minimum` float64 Jacobi smoothing + `huang`/`max_entropy`/`renyi_entropy` empty-bin skipping preserving `math.log` and sequential sums; `6,480/6,480` exact parity), and `fractal_box_counter` (`find_margins` + `count` 8-bit vectorization; `606/606` exact parity); `tools/glyph_pixels_survey.py::_digest` NumPy big-endian serialization (`test_drawstring` `7.70 s -> 1.27 s`) + hermetic `served_urls` in `tests/test_import_url.py` (`14.69 s -> 1.63 s`); content-keyed `_first_line` AST cache in `tests/test_provenance.py` (cutting `fast-gate` to `14 s`, `441 passed in 5.45 s`); `tools/session_witness.py` `findings()` seam + worktree-safe `tests/test_session_witness.py` (`3/3/0`, `NO_TEST_FIRST` `7 -> 6`, `54` swept tools, `756` clauses / `754` firing, `CLAUSE_DEBT` held at `2`); and Tier-1 CI Stage 12 admitting `5` `blockio`-verified pure-offline files (`334 -> 339`, `205 passed` offscreen and native).
- **Final Tier-2 `batch-gate` (Waves 60–61, merged on `main` at `0f803e8f`):** `1,157 s` (`19m17s`: `1,056 s` pytest with `995.0 s` ledger exec across `18,607/18,607` reconciled tests, `0` unexpected reds and `12` known reds; `81 s` `check_clauses` over `54` tools / `756` clauses / `754` firing / `CLAUSE_DEBT=2` / `NO_TEST_FIRST=6`, `19 s` `check_sweep` with only the declared `session_witness` red, and `1 s` `redaction_sweep`; `-7.0%` against Waves 58–59's `1,244 s`, `-76.6%` against Wave 27's `4,934 s`). It is the first Tier-2 total under 20 minutes and the first under `1,000 s` of pytest ledger exec. Tier-1 CI stood at `339` files at that gate.
- **Performance & test hygiene (Waves 62–64, per-component; no Tier-2 total yet):** `tests/conftest.py` consolidates 19 pure state-reset autouse fixtures into one `_no_leaked_ij1_state` fixture with a lazy module-import cache, preserving the exact `--setup-plan` order and file-chooser semantics; `tools/check_clauses.py` and `tools/check_sweep.py` raise `DEFAULT_WORKERS = min(8, os.cpu_count() or 1)` with heaviest-first submission that restores target order (`check_clauses --check` `81 s -> 45–46 s`, byte-identical `rc=0` on 3 consecutive runs; `check_sweep --check` `19 s -> 13–14 s`, exact `--workers 1` parity); bit-exact `image_stack.set_voxel` scalar fast path (`0` new `def`s, `204` new parity tests in `tests/test_image_stack_coerce.py`; `tests/test_duplicator.py` `12.1 s -> 1.07 s`); bit-exact `background_subtracter` overhead trimming in `filter3`/`filter3x3`, `enlarge_image`, `filter_1d` and `line_slide_parabola` (`0` mismatches across `10,734` parity cases); bit-exact bicubic x-weight hoist in `image_processor` (`_cubic_array` calls per gather `20 -> 8`, `0` new `def`s); bounded, stat-validated `(path, mtime_ns, size)` per-JAR caches in `src/pyfiji/fiji_hooks.py` and `tools/scijava_index.py` that return fresh containers (`test_menus` + `test_bridge_rows` `30.5 s -> 19.9 s`; 4-file `fiji_rows` batch `42.3 s -> 36.2 s`); a bounded type-keyed `make_gaussian_kernel` cache and nonzero-divisor `_ieee_div` fast path in `gaussian_blur` (`0` new `def`s, `test_gaussian_blur_3d.py` `7.48 s -> 5.81 s`); module-scoped in-process `api_bench` payloads in `tests/test_benchmarks_hygiene_b40.py` (`15.4 s -> 12.6 s`, subprocess checks intact); bit-exact inlined LCG step in `java_random` (`next_int` and `next_double`, `0` new `def`s); a prebuilt stub repo template and session-filtered `ThreadPoolExecutor(max_workers=4)` in `tests/test_batch_gate_w13.py` (`53.6 s` / `60.9 s -> 28.7–30.9 s`, `3/3` consecutive green, `cap=5` tests isolated); read-only live-tree, table and jar scan memoization in `tests/test_settle_and_sweep.py`, `tests/test_bridge_rows.py` and `tests/test_clipboard_fidelity.py` (`32.8 s -> 17.9 s` combined, exact `check_clauses` `64/64/0`, `4/4/0`, `22/21/0`, zero `tools/` edits); and Tier-1 CI Stage 13 admitting `5` more `w58_7_blockio`-verified offline files (`339 -> 344`, `169 passed / 0 failed / 0 skipped` both offscreen and native). Measured gates: `fast-gate` `14 s` (`248/249` workflows, `441 passed`), `macro_corpus` `240/240`, `python_script_corpus` `50/50`. One brief stopped at its profile gate on `surface_plotter.py` (`w64-3`) and landed nothing. The Waves 62–65 Tier-2 `batch-gate` total has not been measured yet.

### Fixed

- Wave 13/15 TIFF and PNG decoder digests verified headless against ImageJ.
- `tests/test_macro_fidelity_w6.py` restores the `IJ.redirect_error_messages(False)` and `IJ.logs` cleanup that a macro-log leak had dropped (`251/251` in `w6` plus corpus order).
- Wave 46 made line endings deterministic: `newline="\n"` on the remaining 8 `write_text` calls in `src/pyfiji/ext/batch.py` and `src/pyfiji/ext/zarr_writer.py`, with byte-level LF checks in both zero-Qt Layer-B contract suites. Tier-1 CI Stage 7 admitted 11 more `blockio`-verified pure-offline files (`282 -> 293`).
- Wave 48 fixed order-dependent `executer._previous_thread` state in `tests/test_save_as_dispatcher.py` and admitted 13 more `blockio`-verified pure-offline files in Tier-1 CI Stage 8 (`293 -> 306`, `+833` passing CI tests).
- Wave 54 replaced MSYS2 `grep` subprocess calls in `tools/sampled_cells.py` (`spelled()` and `seed_callers()`) with pure-Python bytes-prefiltered walks and exact-input test memoization, fixing bare Windows PowerShell failures (`23 failed -> 47 passed in 5.12 s`), speeding `test_sampled_cells` `17.3 s -> 4.99 s` with byte-identical `sampled_cells --check` and `check_clauses` `17/16/0`.
- Wave 56 replaced the last remaining MSYS2 `grep` subprocess in `tools/*.py` (`tools/menu_census.py::flag_readers`) with a pure-Python bytes-prefiltered walk, fixing bare Windows PowerShell failures (`2 failed -> 78 passed in 0.91 s`, byte-identical `menu_census --check`, `check_clauses` `45/45/0`).

## [0.5.0] - 2026-12-07

### Added

- **Rebrand to Fijera (`pip install fijera`, `import fijera`, `fijera` CLI):**
  - Published the top-level **Fijera** public identity (`name = "fijera"`, `fijera.api`, `fijera.ext`, `fijera.ij1`, `fijera` CLI, `fijera.plugins` entry points, `packaging/fijera.spec`, `packaging/conda-recipe/meta.yaml`, wordmark SVGs, and `CITATION.cff`) while preserving `import pyfiji`, the `pyfiji` CLI, `pyfiji.plugins`, and `src/pyfiji/` compatibility in `v0.5.0`.

- **Layer-A ImageJ 1.x Parity Expansion (Batches 26–37, `423` running menu rows):**
  - Transcribed `ParticleAnalyzer` raster `show=` outputs (`Masks`, `Count Masks`, `Outlines`, `Bare Outlines`, `Ellipses` + `EllipseFitter.draw_ellipse`), `in_situ`, circularity filtering, and 4-connected `four` wand mode, plus `RoiManager` `split` / `multi_plot` / `interpolate_rois` (`BinaryInterpolator`, `RoiInterpolator`, `ShapeRoi.get_rois`).
  - Transcribed `ij.measure.Minimizer` Nelder-Mead optimizer, full `CurveFitter` (including `doCustomFit` via `Tokenizer` + `Interpreter`), `Fit.*` and `Plot.*` macro namespaces, interactive `PlotWindow` controls, and `ij.macro.Debugger` / `FunctionFinder` / `#include`.
  - Transcribed `FFT.c2c2DFFT`, `FFT.unpad`, RGB `FFTFilter` & `FFTCustomFilter`, bicubic `ImageProcessor.resize` / `scale`, remaining `MaximumFinder` arms, `ThresholdAdjuster` (`NaN Background` + all 17 modes), `ContrastAdjuster`, `Filler`, `MontageMaker`, `SubHyperstackMaker`, `CompositeConverter` / `RGBStackConverter` / `HyperStackReducer` / `RGBStackMerge`, `Opener` URL/Exif/RGB48/DICOM paths, and `ImageRoi` drawing.
  - Reached **423** running menu rows (`527` drawn, `425` registered commands), **0** remaining `NeedsMechanism` backlog entries, and **90** remaining refusing `def`s across **383** modules.
- **Cleanroom Layer-B Bioimaging & I/O Suite (`pyfiji.ext` 32 modules, `pyfiji.api` 157 exports, Batches 38–41):**
  - **Analysis & Restoration:** `pyfiji.ext.colocalization` (Pearson, Manders, Li ICQ, Costes auto-threshold & significance), `tracking` (LoG/DoG spot detection & LAP linking), `deconvolution` (Gaussian/Airy PSF, RL-TV, Wiener, shading correction), `morphology3d` (3D mathematical morphology, surface area, sphericity), `spectral` (NNLS unmixing, FRET, FRAP, decay fitting), `stitching` & `registration`, `filaments` (Frangi vesselness, Dijkstra tracing, skeleton topology), `segmentation` (watershed nuclei, cytoplasm Voronoi, GLCM texture, spatial stats), `optical_flow` (LK, HS, pyramid, PIV, kinematics, elastic stack registration), `smlm` (2D Gaussian LSQ/WLSQ/MLE with CRLB, drift correction, FRC), `profiling` (kymograph, radial/azimuthal, structure tensor), `volumes` (isotropic resampling, ortho views, depth-coded projections, oblique reslice), `denoise` (bilateral, Perona-Malik, NLM, Anscombe, EDOF), `timeseries` (bleach correction, deflicker, neuropil traces, dF/F0, AR(1) calcium deconvolution), `pathology` (Ruifrok-Johnston & Macenko stain deconvolution, H-score), `morphometry` (2D/3D local thickness, Euler characteristic, trabecular, MIL anisotropy, Sholl, fractal lacunarity), `classify` (pure-NumPy Random Forest pixel & object classifiers), and `fourier` (bandpass, destriping, *à trous* wavelets, Gabor banks, FLIM phasor, TIE phase retrieval).
  - **Formats, Pipelines & CLI:** Pure-Python NIfTI-1 (`.nii`/`.nii.gz`), MRC/CCP4, NRRD, and OME-NGFF v0.4/v0.5 `.ome.zarr` I/O, Fiji Jython scripting shim (`pyfiji.ext.scripting`), declarative YAML/JSON runner (`pyfiji.ext.pipeline`, `--pipeline`, `--set`), HTML QC sheets & BIDS sidecars (`pyfiji.ext.reporting`, `--qc-report`), `--inspect`, `--dry-run`, and `--resume`.
- **Optional Layer-B Bioimaging GUI Plugin Pack ([`examples/plugins/bioimaging_suite/`](examples/plugins/bioimaging_suite/README.md)):**
  - Exposes 8 Layer-B workflows under `Plugins > PyFiji Bioimaging` (`Deconvolution (RL-TV / Wiener)...`, `Colocalization & Costes...`, `3D Segmentation & Morphology...`, `LAP Particle Tracking...`, `Stain Deconvolution & H-Score...`, `2D Grid Stitching & Registration...`, `Trainable Pixel Classifier...`, `Declarative Pipeline Runner...`) via both `pyfiji.config` and `entry_points(group="pyfiji.plugins")` while keeping bare installs at `invented == 0`.
- **Validation, Macro Corpus Expansion & Distribution Readiness:**
  - Expanded [`benchmarks/macro_corpus.py`](benchmarks/macro_corpus.py) to **240/240 passing** macros and [`benchmarks/api_bench.py`](benchmarks/api_bench.py) to **22/22** display-free benchmarks (`PySide6` never imported).
  - Added [`tests/test_layer_b_validation.py`](tests/test_layer_b_validation.py) validating 10 Layer-B modules against analytical ground truths and mathematical invariants.
  - Added preview `conda-forge` recipe at [`packaging/conda-recipe/meta.yaml`](packaging/conda-recipe/meta.yaml) and bumped package version to `0.5.0`.

### Changed

- **Hot-Path Performance Optimizations (`src/pyfiji/api.py`, `pyfiji.ext`):**
  - Cropped `api.mask_to_roi` to tight bounding boxes with `roi.set_location` and vectorized `api.labels_to_rois` into a single `np.nonzero` + `np.minimum.at`/`np.maximum.at` pass (`labels_rois_roundtrip` **1,171.4 ms → 84.9 ms**, **13.8×** cold / **33.6×** warmed speedup, bit-identical ROIs).
  - Vectorized `pyfiji.ext.timeseries.deconvolve_calcium_ar1` via BLAS Gram matrix / padded `rfft` (**7.5×** faster), `pyfiji.ext.analysis3d.distance_transform_3d`, and `pyfiji.ext.morphometry.local_thickness_2d`/`3d` via isotropic ball dominance pruning (**3.9×** faster, **2.4×** lower peak RAM). Total `api_bench.py --suite all` wall time dropped **2,034.3 ms → 621.2 ms** warmed (**688.8 ms** post-optimization run).

### Fixed

- Retired both remaining `LIVE` stale absence docstrings in `tools/silent_arms.py` (`src/pyfiji/ij1/results_table.py`, `src/pyfiji/ij1/image_plus.py`), reducing live stale candidates from `2` to `0` (`RULED = {}`).
- Normalized line-ending hashing in `tools/dicom_dictionary.py` (`LF`/`CRLF`-invariant digest) for cross-platform worktrees and CI.

## [0.4.0] - 2026-11-27

### Added

- **`Plugins > Utilities > Threads` (`ThreadLister`, `#652`, PR `#660`)**:
  - Transcribed `ij.plugin.ThreadLister` under ADR 0018 R1 (`3 kept / 0 renamed / 4 dropped`) alongside `text_panel.append_rows` and `text_window.open_string_window` / `open_text_window`, reaching **420** running menu rows and retiring the final `NeedsMechanism` backlog entry (**0** remaining backlog mechanisms).
- **Full `ij.gui.Overlay` & overlay commands (`#650`, `#654`, `#653`)**:
  - Transcribed `ij.gui.Overlay` (Ruling R2), `Image > Overlay > Labels...`, `Overlay Options...` in `RoiProperties`, `Overlay.rotate` wiring in `Rotator` and `Transformer`, `Overlay.*` macro built-ins, and `Overlay.is_selectable()` in `Image > Show Info...` (`#653`).
- **`File > Print...` (`#651`, R5), `Plugins > Install...` (`#656`, ADR 0022 R4), and `AVI_Writer` composite/hyperstack/overlay export**:
  - Added QPrinter / QPrintDialog printing (`pyfiji.ij1.printer`), plugin installation (`#656`), and composite/hyperstack/overlay AVI export.
- **Additional IJ1 macro & Python API parity**:
  - Added `Stack.*` calibration/units, `IJ.*`, `String.*`, `Table.*` selection/list, `Dialog.createNonBlocking`, and backed `setOption` arms, plus `pyfiji.api` `batch_process`, `DataFrame` bridge, `show_overlay`, `Save as OME-Zarr...`, offline sample datasets, and QUAREP-LiMi helpers.
  - Expanded [`benchmarks/macro_corpus.py`](benchmarks/macro_corpus.py) to **70/70** passing bioimaging macros and added [`benchmarks/api_bench.py`](benchmarks/api_bench.py).
- **Repository, documentation, and CI tooling (`#665`, `#667`, `#668`, `#669`, `#675`, `#676`, `#677`, `#678`, `#679`)**:
  - Added PyFiji wordmark logo (`#679`), [`docs/validation.md`](docs/validation.md) (`#669`), community health files (`#667`), bundled third-party license notices (`#668`), `ruff.toml`, `.pre-commit-config.yaml`, SPEC 0 `docs/python-support.md` (`#665`), `pytest --tier1` (`#676`), `CITATION.cff` CI validation (`#677`), and Dependabot (`#678`).

### Changed

- Removed the empty `tools = []` optional extra from `pyproject.toml`.

### Fixed

- Fixed Qt repaint race in `#364`.

## [0.3.0] - 2026-11-25

### Added

- **Live multi-channel `Channels Tool` (`pyfiji.ij1.channels`, `pyfiji.ui.channels`)**:
  - Transcribed live checkbox toggling in `COMPOSITE` mode (`active_states`, `checkbox_toggled`), synchronized `COLOR` / `GRAYSCALE` channel selection, and signal-safe `ChannelsWindow` repaint updates, retiring `ACTIVE_CHANNELS_SENTENCE`.
- **Expanded IJ1 macro parity (`Stack.*`, `Dialog.*`, `File.*`, `Table.*`) & `Executer` ladder wiring**:
  - Transcribed 8 `Stack.*` hyperstack & display-mode built-ins (`Stack.setDimensions`, `Stack.setDisplayMode`, `Stack.getDisplayMode`, `Stack.setActiveChannels`, `Stack.getActiveChannels`, `Stack.toggleChannel`, `Stack.swap`, `Stack.getStatistics`) in `src/pyfiji/ij1/functions.py`.
  - Transcribed 14 `Dialog.*` built-ins (`addDirectory`, `addImageChoice`, `addFile`, `addNumber`, `addSlider`, `addCheckboxGroup`, `addHelp`, `addToSameRow`, `enableYesNoCancel`, `setLocation`, `getLocation`, `getNumber`, `getImageChoice`, `getYesNoCancel`; `DIALOG_MEMBERS` 12 → 26).
  - Transcribed high-traffic `File.*` (`File.open`, `File.close`, `File.openAsRawString`, `File.directory`, `File.name`, `File.nameWithoutExtension`, `File.setDefaultDir` / `getDefaultDir`, `File.openSequence`) and `Table.*` (`Table.saveColumnHeaders`, `Table.applyMacro`, `Table.showArrays`) macro built-ins.
  - Wired `Executer` menu ladder fallback rungs (`lut`, `example`, `macro`, `repeat`) in `src/pyfiji/ij1/executer.py` over existing `ij1` modules while preserving ADR 0020 undeclared `plugins/*.py` and non-Python JVM script refusals.
- **Python ecosystem interop & cloud-native OME-Zarr writer (`pyfiji.api`, `pyfiji.ext.zarr_writer`)**:
  - Added `get_calibration` / `set_calibration`, `labels_to_rois` / `rois_to_labels`, zero-dependency `to_napari_layer` / `from_napari_layer`, and lazy `to_xarray` / `from_xarray` bridges in `pyfiji.api` (100% display-free).
  - Added cleanroom Layer-B OME-NGFF v0.4 `.ome.zarr` writer (`pyfiji.ext.zarr_writer`, `api.save_ome_zarr`) supporting 2D/3D/5D/RGB and `VirtualImagePlus` inputs, multi-scale pyramids (`levels`), `omero` channel metadata, physical unit normalization, and `zarr` v2/v3 backends.
- **Display-free headless folder batch runner (`pyfiji.ext.batch`, `pyfiji --batch-folder`)**:
  - Added `discover_files` and `run_batch_folder` plus `--batch-folder`, `--pattern`, `--recursive`, `--out-dir`, `--virtual`, `--fail-fast`, and `--json` CLI reporting across `.ijm` macros, `--eval`, `.py` scripts, and `--run` commands without importing `PySide6`.
- **Cleanroom `ome_io` GUI plugin & Python API / Ecosystem Guide**:
  - Added [`examples/plugins/ome_io/`](examples/plugins/ome_io/README.md) (`Open Virtual TIFF / OME-TIFF...` and `Save as OME-TIFF...` via both `pyfiji.config` and `entry_points`), completing 5 cleanroom reference plugins, alongside [`docs/python-api.md`](docs/python-api.md).
- **50-macro community benchmark corpus ([`benchmarks/macro_corpus.py`](benchmarks/macro_corpus.py), [`benchmarks/README.md`](benchmarks/README.md))**:
  - Expanded from 40 to **50 realistic bioimaging `.ijm` macros** (**50/50 passing** in ~4.9 s total, max peak `tracemalloc` ~1.9 MB; **13/13** pure-IJ1 headless subset matching **83/83** ImageJ 1.54p metrics exact).
- **Release documentation ([`docs/releases/v0.3.0.md`](docs/releases/v0.3.0.md))**:
  - Added `v0.3.0` GitHub release notes and Image.sc community announcement draft.

### Fixed

- **Cross-platform Drag-and-Drop UX & Qt 6.12 compatibility (`pyfiji.ui.drag_and_drop`, `pyfiji.ij1.drag_and_drop`)**:
  - Hardened `QUrl` / percent-encoded / `text/uri-list` decoding across Windows, macOS, and Linux, `.ome.zarr`/`.zarr` directory routing through `Opener`, `.ijm`/`.py`/`.roi`/Layer-B format drops, and Qt 6.12 `QPointF` drag event construction in `tests/test_drag_and_drop_b19.py` (0 `DeprecationWarning`s).
- **3-OS CI stability & LF checkout guarantees**:
  - Guarded PySide6 `QImage` buffer lifetimes (`tests/test_hidpi_canvas.py`), unparented Qt widget teardown and Linux `offscreen` `QApplication.shutdown` (`tests/conftest.py`), excluded `PySide6-Essentials 6.12.0` on Linux Python 3.10, and enforced LF `-text` rules in `.gitattributes`.

## [0.2.1] - 2026-11-24

### Added

- **Layer-B OME-TIFF hyperstack writer (`pyfiji.ext.writers`, `pyfiji.api.save_ome_tiff`)**:
  - Writes 2D, 3D, 5D (`TZCYX`), RGB, and `VirtualImagePlus` hyperstacks to standards-compliant OME-TIFF with physical pixel calibration (`PhysicalSizeX/Y/Z`, units, `TimeIncrement`), channel names, and optional Deflate/LZW compression, with bare-menu-safe `OmeTiffWriter` registration (`invented == 0`).
- **Display-free CLI diagnostics (`pyfiji --info`, `--list-plugins`, `--json`)**:
  - Inspect PyFiji version, Python/OS/Qt environment, optional format/codec extras, and discovered plugins without launching Qt or requiring a display server.
- **Cross-platform HiDPI / DPR hardening (`pyfiji.ui.canvas`, `pyfiji.ui.image_window`)**:
  - Hardened coordinate mapping, zoom, ROI hit-testing, and crisp offscreen painting across `1.0x`, `1.25x`, `1.5x`, and `2.0x` Retina/HiDPI display scaling on Windows, macOS, and Linux.
- **Additional IJ1 macro & image-processing parity**:
  - Transcribed `getProfile()`, 1-arg `setColor(double)` (with `fillColorSet` latching), `bitDepth()`, `getThreshold(lower, upper)`, `File.getName()`, `File.getNameWithoutExtension()`, `lastIndexOf()`, `Analyzer.getRedirectImage` / `ParticleAnalyzer` redirect measurements, and `OvalRoi.draw` with crisp AA=OFF rasterization.
  - Expanded the community macro benchmark corpus ([`benchmarks/macro_corpus.py`](benchmarks/macro_corpus.py)) from 25 to **40 macros** (**40/40 passing**, **83/83** headless ImageJ 1.54p reference metrics exact).
- **Two additional cleanroom reference plugins & automated 3-OS release pipeline**:
  - Added [`examples/plugins/coloc_quant/`](examples/plugins/coloc_quant/README.md) (Pearson/Manders colocalization) and [`examples/plugins/particle_tracker/`](examples/plugins/particle_tracker/README.md) (nearest-neighbor 2D+T particle tracking).
  - Added [`.github/workflows/release.yml`](.github/workflows/release.yml) for automated 3-OS (`windows-latest`, `ubuntu-latest`, `macos-latest`) wheel/sdist + PyInstaller one-folder release builds and `SHA256SUMS.txt`.

### Fixed

- **True 3-OS runtime & CI parity (Windows, Ubuntu Linux, macOS)**:
  - Fixed POSIX memory detection (`/proc`/`resource` on Linux, `sysctl` on macOS), URL/external launcher (`open`/`xdg-open`), macOS `~/Library/Preferences/IJ_Prefs.txt` and read-only prefs resilience, non-native menu bar styling on macOS/Linux, and `Liberation Sans` fallback when `Arial` is absent.
  - Fixed `menus.py` plugin discovery on POSIX path separators, Windows-style path handling in `File.getParent()`, `DirectoryChooser` macOS Qt routing, `tools/fiji_locks.py` non-Windows imports, and LF `.gitattributes` rules for Windows CI checkouts.
  - Fixed `Binary.outline` `snapshotCopyMode` behavior under `blackBackground=true`.
  - Gated optional PyPI Trusted Publishing in `.github/workflows/release.yml` behind `vars.ENABLE_PYPI_PUBLISH == 'true'`.

### Changed

- Bumped package version from `0.2.0` to `0.2.1` (`pyproject.toml`, `src/pyfiji/__init__.py`).

## [0.2.0] - 2026-11-23

### Added

- **Two-layer architecture ([ADR 0023](docs/adr/0023-layer-b-extensions.md))**: strict one-way separation between Layer A (`pyfiji.ij1` public-domain ImageJ 1.54p transcription + `ij` compatibility facade, keeping `invented == 0` on bare installs) and Layer B (`pyfiji.ext` + `pyfiji.api` cleanroom, MIT-compatible Python extensions integrated into the GUI, macros, and Python scripts without copying GPL Fiji Java source).
- **Stable public Python API (`pyfiji.api`)**:
  - Zero-copy `to_numpy` / `from_numpy` (`ImagePlus` ↔ NumPy views for 8-bit, 16-bit, 32-bit float, RGB, multi-slice stacks, and 5D `(T, Z, C, H, W)` hyperstacks).
  - `roi_to_mask` / `mask_to_roi` for boolean NumPy mask ↔ ImageJ `Roi` conversion.
  - `results_to_dicts` / `dicts_to_results` for `ResultsTable` ↔ Python row dict conversion.
  - Session helpers `active_image`, `run`, and `open_image(..., virtual=False)` (including `virtual=True` lazy streaming).
- **`pip`-installable plugin discovery & flagship reference plugins**:
  - Standard `importlib.metadata` discovery via `entry_points(group="pyfiji.plugins")` (`pyfiji.ext.entry_points`) alongside drop-in `<imagej>/plugins/<Name>/pyfiji.config` directory plugins ([`docs/plugins.md`](docs/plugins.md)).
  - Two cleanroom reference plugins under [`examples/plugins/`](examples/plugins/):
    - [`examples/plugins/seg_demo/`](examples/plugins/seg_demo/README.md) (`Plugins > PyFiji Examples > Nuclei Segmentation Demo...`) — NumPy Otsu / optional Cellpose or scikit-image segmentation, ROI Manager / overlay output, and `ResultsTable` measurements.
    - [`examples/plugins/batch_quant/`](examples/plugins/batch_quant/README.md) (`Plugins > PyFiji Examples > Batch Folder Quantifier...`) — multi-channel folder quantification across TIFF, OME-TIFF, `.npy`, and Pillow formats with CSV export.
  - Built-in **Editor** `.py` execution (`src/pyfiji/ui/editor.py`) now captures Python `stdout`, `stderr`, and formatted tracebacks and routes them cleanly to `IJ.log(...)`.
- **Complete `AutoThresholder` & cleanroom `Image > Adjust > Auto Threshold`**:
  - Transcribed all 17 public-domain `AutoThresholder` methods in `pyfiji.ij1.auto_thresholder`, verified 255/255 exact against headless ImageJ 1.54p.
  - Added cleanroom Layer-B GUI command `Image > Adjust > Auto Threshold` (`pyfiji.ext.auto_threshold`), closing Workflow `1.4` and lifting the 10-workflow acceptance suite (`workflows/run.py`) to **248/249 graded steps passing (99.6%)** (Workflows 1–8 and 10 at 100%; only Workflow `9.35` TIFF compression 7 remains deliberately refused to match ImageJ 1.x).
- **Microscope & scientific format intake (`pyfiji.ext.readers`)**:
  - Wired `Opener`'s `HandleExtraFileTypes` and TIFF postprocessor seams so GUI `File > Open...`, drag-and-drop, `IJ.open()`, and `--open` support OME-TIFF physical pixel calibration (`PhysicalSizeX/Y/Z`, units, channel names), `.npy`/`.npz`, and `.bmp`/`.webp`.
  - Added optional `pip install "pyfiji[formats]"` extra for Nikon `.nd2`, Zeiss `.czi`, Leica `.lif`, and OME-NGFF `.ome.zarr` / `.zarr`.
  - Updated [`packaging/pyfiji.spec`](packaging/fijera.spec) to automatically bundle `imagecodecs` for LZW-compressed TIFF support in standalone one-folder distributions when installed.
- **Lazy O(1)-RAM `VirtualStack` (`pyfiji.ext.virtual_stack`)**:
  - Added `TiffVirtualStack` and `open_virtual_tiff` / `pyfiji.api.open_image(path, virtual=True)` with bounded LRU slice caching (`cache_size=4`), OME-XML and ImageJ calibration support, and deterministic file-handle cleanup on Windows (measured 50 MB 100-slice × 512×512 uint16 stack in 2.60 MB peak Python RAM via `tracemalloc`).
- **Cross-platform CI, governance, benchmarks, & release tooling**:
  - Cross-platform GitHub Actions CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) across `windows-latest`, `ubuntu-latest`, and `macos-latest` on Python 3.10 and 3.12, plus `Liberation Sans` cross-platform font fallback (`src/pyfiji/ui/fonts.py`) and [`licenses/OFL-1.1.txt`](licenses/OFL-1.1.txt).
  - LGPLv3 §4(c) Qt notice footer on the `About ImageJ...` window, [`CONTRIBUTING.md`](CONTRIBUTING.md), and the Tier-1 fast verification gate (`.claude/exec/fast-gate`).
  - `pyfiji --version` / `-V` CLI flag, [`packaging/release_check.py`](packaging/release_check.py) pre-release check, wheel `OFL-1.1.txt` validation in [`packaging/build_onefolder.py`](packaging/build_onefolder.py), and the 25-macro community benchmark corpus ([`benchmarks/macro_corpus.py`](benchmarks/macro_corpus.py), [`benchmarks/README.md`](benchmarks/README.md)).

### Changed

- Bumped package version from `0.1.0` to `0.2.0` (`pyproject.toml`, `src/pyfiji/__init__.py`).
- Updated missing-`imagecodecs` LZW TIFF refusal messages in `pyfiji.ij1.opener` to include an actionable `pip install "pyfiji[codecs]"` hint.

## [0.1.0] - 2026-11-22

### Added

- Initial pure-Python ImageJ 1.54p / Fiji desktop GUI (`PySide6-Essentials` + `NumPy`, no JVM), macro engine, and `ij` camelCase compatibility package.
- Interactive `Canvas` selection tools, `Wand` tracing & `IJ.do_wand`, `Roi` handle move/resize geometry, and built-in `Editor` `Run` execution for `.ijm` macros and `.py` scripts.
- CLI startup and headless script runner (`--open`, `--demo`, `--no-prefs`, `--ijpath`, `--batch`, `--macro`, `--eval`, `--run`).
- Tracked 10-workflow IJ1 acceptance suite (`workflows/run.py`, **247/249 graded workflows passing**), derived refusal inventory ([`docs/unbuilt-inventory.md`](docs/unbuilt-inventory.md)), MIT [`LICENSE`](LICENSE), LGPLv3 compliance notices ([`licenses/NOTICE.md`](licenses/NOTICE.md)), and Windows one-folder PyInstaller packaging spec ([`packaging/pyfiji.spec`](packaging/fijera.spec), [`packaging/build_onefolder.py`](packaging/build_onefolder.py)).
