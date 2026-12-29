"""Cross-platform GitHub Actions CI, SIL OFL-1.1 license, and Liberation Sans fallback tests (B13-4)."""
from __future__ import annotations

import pathlib
import re

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QFontInfo

from pyfiji.ij1 import fonts as ij1_fonts
from pyfiji.ui import fonts as ui_fonts

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
OFL_LICENSE = REPO_ROOT / "licenses" / "OFL-1.1.txt"
NOTICE_MD = REPO_ROOT / "licenses" / "NOTICE.md"

EXPECTED_TIER1_FAST_TESTS = (
    "tests/test_provenance.py",
    "tests/test_plugins.py",
    "tests/test_ext_layer.py",
    "tests/test_api.py",
    "tests/test_ext_readers.py",
    "tests/test_auto_thresholder_all.py",
    "tests/test_auto_threshold_ext.py",
    "tests/test_lgpl_about_notice.py",
    "tests/test_fast_gate.py",
    "tests/test_crossplat_ci.py",
    # Admitted to Tier-1 in Wave 14 (W5-12 test files plus three modified offline files).
    "tests/test_line_float_bounds_w5.py",
    "tests/test_opener_zip_stream_w5.py",
    "tests/test_avi2_index_w6.py",
    "tests/test_macro_fidelity_w6.py",
    "tests/test_threshold_dispatch_w6.py",
    "tests/test_tiff_utf16_w6.py",
    "tests/test_avi_offset_wrap_w7.py",
    "tests/test_ij_table_lifecycle_w7.py",
    "tests/test_oval_maxima_w7.py",
    "tests/test_ij_conformance_diagnostics.py",
    "tests/test_ome_roundtrip_w9.py",
    "tests/test_reader_axes_w10.py",
    "tests/test_ij_conformance_ci_w11.py",
    "tests/test_reproduce_validation.py",
    "tests/test_unpatched_oracle_w11.py",
    "tests/test_validation_examples_w12.py",
    "tests/test_bench_core.py",
    "tests/test_ij_conformance.py",
    "tests/test_virtual_stack.py",
    # Admitted in Stage 2 (W19.3): fast pure-Python files measured at <~3s each.
    "tests/test_png_writer.py",
    "tests/test_tiff_numeric_w15.py",
    "tests/test_zip_output_stream.py",
    "tests/test_workflow_scoreboard.py",
    "tests/test_fijera_alias_order.py",
    "tests/test_ij_command_dialogs.py",
    "tests/test_ij_calibration_options.py",
    "tests/test_zarr_reader_integrity.py",
    "tests/test_fitter.py",
    "tests/test_generic_dialog.py",
    "tests/test_hyper_stack_maker.py",
    "tests/test_lut_loader.py",
    "tests/test_memory_monitor.py",
    "tests/test_prefs.py",
    "tests/test_results_table.py",
    "tests/test_roi.py",
    "tests/test_toolbar.py",
    "tests/test_undo.py",
    "tests/test_opener_missing_file.py",
    "tests/test_unknown_run_command.py",
    "tests/test_macro_1_54p_fidelity.py",
    "tests/test_clipboard.py",
    # Admitted in Stage 3 (W21.5): pure-offline, non-tools files each under 2.0 s, run and
    # passing with QT_QPA_PLATFORM=offscreen and on native Windows Qt. Excluded from the
    # candidate pool: test_dialog_position (offscreen frame height), test_ralph_session_limit
    # (pwsh and Windows-only .NET TimeZoneInfo IDs), test_menu_bar_vs_fiji (font-metric pixel
    # widths), test_ij_dialog_values_w9 and test_ij_nonblocking_w11 (fiji_live only).
    "tests/test_analyzer_feret_limit.py",
    "tests/test_composite_to_rgb.py",
    "tests/test_crossplat_core.py",
    "tests/test_display_range.py",
    "tests/test_edit_options_dialogs.py",
    "tests/test_executer_open_recent.py",
    "tests/test_fiji_hooks.py",
    "tests/test_fills.py",
    "tests/test_format_roundtrips.py",
    "tests/test_icon_strings.py",
    "tests/test_ij_compat.py",
    "tests/test_image_canvas.py",
    "tests/test_image_info.py",
    "tests/test_image_statistics.py",
    "tests/test_image_window.py",
    "tests/test_macro_runner_python.py",
    "tests/test_memory_and_arrow_options.py",
    "tests/test_opener_text_and_scripts.py",
    "tests/test_readers.py",
    "tests/test_refusal_hierarchy.py",
    "tests/test_roi_feret.py",
    "tests/test_roi_handles.py",
    "tests/test_roi_manager_macro.py",
    "tests/test_search_and_tasks.py",
    "tests/test_stack_writer.py",
    "tests/test_status_bar.py",
    "tests/test_wand_do_wand.py",
    "tests/test_window_organizer.py",
    "tests/test_window_organizer_qt.py",
    "tests/test_zoom.py",
    # Admitted in Stage 4 (W25.5): pure-offline, non-tools files each under 3.0 s. Ubuntu is
    # audited statically and run under QT_QPA_PLATFORM=offscreen on Windows (no local Linux
    # runner). fiji_live tests in test_ij_conformance_w22 skip by default (tests/conftest.py).
    # Rejected: test_new_plugin_editor_rows (reads build/ij1src/); the Stage 3 exclusions stand.
    "tests/test_image_converter.py",
    "tests/test_ij_conformance_w22.py",
    "tests/test_lut_applier.py",
    "tests/test_macro_builtins_array_table.py",
    "tests/test_macro_builtins_b15.py",
    "tests/test_macro_builtins_image_io.py",
    "tests/test_macro_builtins_str_math.py",
    "tests/test_options.py",
    # Admitted in Stage 5 (W35A-1): 28 pure-offline, non-Qt-window, non-subprocess files each under
    # 3.0 s, passing natively on Windows and under QT_QPA_PLATFORM=offscreen; Ubuntu/macOS are
    # audited statically (no ij1src, Fiji.app, jar, hel1.tif or IJ_Prefs.txt read at run time;
    # docs/wayfinder tables and hel1_mapping.json are tracked). Rejected: test_file_opener
    # (reads FileOpener.java), test_selection_create (reads Selection.java), test_event_listener
    # (globs build/ij1src), test_selection_remaining (reads Selection.java at :170),
    # test_selection_cluster_a (imports Qt RoiManagerWindow via show_listener and app fixture),
    # test_ij_conformance_w33 (subprocess.run of the runner), test_slice_readers (loads
    # tools/slice_survey and needs the untracked slice fixture), test_image_color_rows (fails
    # alone: ImagePlus.show_listener unset without the window suite loaded first).
    "tests/test_analyzer_redirect_and_oval.py",
    "tests/test_options_overlay.py",
    "tests/test_stack_reverser.py",
    "tests/test_raster_painter_unantialiased.py",
    "tests/test_roi_encoder.py",
    "tests/test_oval_mask_reference.py",
    "tests/test_glyph_grey.py",
    "tests/test_zproject_reference.py",
    "tests/test_affine_fit.py",
    "tests/test_headless_message_box.py",
    "tests/test_transformer.py",
    "tests/test_filler.py",
    "tests/test_convert.py",
    "tests/test_convert32.py",
    "tests/test_image_plus.py",
    "tests/test_substack_maker.py",
    "tests/test_adjust_rows.py",
    "tests/test_selection_rows.py",
    "tests/test_resizer.py",
    "tests/test_rgb_stack_merge.py",
    "tests/test_filters.py",
    "tests/test_scaler.py",
    # Admitted in Stage 6 (W43-1): 14 files verified clean in a CI clone (no build/ tree, blockio).
    # Rejected: test_open_dialog, test_bat_cochlea_volume, test_jdk_decoded_rows, test_analyze_rows
    # (unguarded build/samples or build/ij1src reads); test_ij_nonblocking_w11 and
    # test_ij_dialog_values_w9 (fiji_live-only, skip-only in CI).
    "tests/test_concatenator.py",
    "tests/test_shadows.py",
    "tests/test_binner.py",
    "tests/test_no_faithful_form.py",
    "tests/test_file_saver.py",
    "tests/test_new_image.py",
    "tests/test_rank_filters.py",
    "tests/test_z_axis_profiler.py",
    "tests/test_converter_rows.py",
    "tests/test_contrast_enhancer.py",
    "tests/test_calibrate.py",
    "tests/test_plugin_filter_runner.py",
    "tests/test_stack_editor.py",
    "tests/test_image_color_rows.py",
    # Admitted in Batch Q (W44A): zero-Qt Layer-B I/O and workflow contract suites (blockio + --noconftest verified).
    "tests/test_layer_b_io_contracts.py",
    "tests/test_layer_b_workflow_contracts.py",
    # Admitted in Stage 7 (W46.3): 11 pure-offline, blockio-verified fast files (282 -> 293).
    "tests/test_plug_in_frame.py",
    "tests/test_selection_cluster_a.py",
    "tests/test_selection_remaining.py",
    "tests/test_batch_rows.py",
    "tests/test_overlay_labels.py",
    "tests/test_destination_check.py",
    "tests/test_ij_conformance_w33.py",
    "tests/test_ij_conformance_w38.py",
    "tests/test_slice_readers.py",
    "tests/test_event_listener.py",
    "tests/test_import_sequence.py",
    # Admitted in Stage 8 (W48.5): 13 pure-offline, blockio-verified fast files (293 -> 306).
    "tests/test_interactive_interpreter.py",
    "tests/test_import_rows.py",
    "tests/test_save_as_dispatcher.py",
    "tests/test_threshold_adjuster.py",
    "tests/test_images_to_stack.py",
    "tests/test_compiler_rows.py",
    "tests/test_command_lister.py",
    "tests/test_stacks_tools_rows.py",
    "tests/test_jpeg_writer.py",
    "tests/test_calibration_bar.py",
    # Admitted in Stage 9 (W50.5): 13 zero-hazard, blockio-verified fast files (306 -> 319).
    "tests/test_quit_qt.py",
    "tests/test_non_blocking_generic_dialog.py",
    "tests/test_flatten.py",
    "tests/test_macros_rows.py",
    "tests/test_new_plugin.py",
    "tests/test_plug_in_dialog.py",
    "tests/test_file_rows.py",
    "tests/test_save_as_rows.py",
    "tests/test_roi_manager.py",
    "tests/test_analyze_tools_rows.py",
    "tests/test_live_menu_bar.py",
    "tests/test_overlay_commands.py",
    "tests/test_command_thread.py",
    # Admitted in Stage 10 (W52-6): 5 remaining <4s non-tool offline files verified under both
    # QT_QPA_PLATFORM=offscreen and native Windows with the CI-clone blockio plugin (137 passed,
    # 6 skipped; Fiji.app refs strictly inside skipif guards). Rejected: test_command_marshal
    # (blockio failure), test_stack_window (2 offscreen failures).
    "tests/test_repeat_command.py",
    "tests/test_particle_analyzer.py",
    "tests/test_lut_viewer.py",
    "tests/test_main_window.py",
    "tests/test_command_registry.py",
    # Admitted in Stage 11 (W58-7): 10 fast pure-offline files verified under both
    # QT_QPA_PLATFORM=offscreen and native Windows with the CI-clone blockio plugin (0 failures,
    # 0 skips each). Rejected: test_tracked_size (:106-127 asserts the .git/hooks pre-commit hook
    # and live index bytes), test_samples_survey (reads .git / live repo state),
    # test_dialogpos_survey (clean findings() depends on host monitor geometry),
    # test_canvas_pixels_survey (test_live_tree_is_clean fails under blockio, :31),
    # test_zproject (2 blockio failures, 5 skips, 2.6 s+), test_conftest_qt_cleanup (6.5 s native).
    "tests/test_affine_fit_survey.py",
    "tests/test_install_drift.py",
    "tests/test_jar_plugins.py",
    "tests/test_prefs_isolation.py",
    "tests/test_import_survey.py",
    "tests/test_url_open_survey.py",
    "tests/test_redaction_sweep.py",
    "tests/test_dicom_dictionary.py",
    "tests/test_roi_bounds_survey.py",
    "tests/test_stackwindow_survey.py",
    # Admitted in Stage 12 (W60-7): 5 pure-offline files verified under both
    # QT_QPA_PLATFORM=offscreen and native Windows with the CI-clone blockio plugin (205 passed,
    # 0 failures, 0 skips). Rejected: test_options_census and test_analyze_rows (each fails under
    # blockio: build/ij1src-dependent), test_port_barrier (9.5 s call, over the 3.5 s bar),
    # test_smfret_reference (:145 hashes raw bytes; .gitattributes does not pin the file -text, so
    # a CRLF checkout changes the digest), test_jdk_decoded_rows (needs build/samples via
    # cached_sample).
    "tests/test_zproject_survey.py",
    "tests/test_run_order_tiers.py",
    "tests/test_image_census.py",
    "tests/test_empty_cells.py",
    "tests/test_outside_jvm.py",
    # Admitted in Stage 14 (W68-2): 5 pure-offline files verified under both
    # QT_QPA_PLATFORM=offscreen and native Windows with the CI-clone blockio plugin (237 passed,
    # 0 failures, 0 skips each way, slowest call 0.26 s). Rejected: test_menu_census (one
    # conditional skip: the pinned ij1 source is not unpacked), test_command_effects_join (its
    # --check compares the rendered join to committed .tsv/JS files not pinned -text, so a CRLF
    # checkout can change the comparison, and it carries two skipif guards).
    "tests/test_image_stack_coerce.py",
    "tests/test_fiji_hooks_cache.py",
    "tests/test_scijava_index_cache.py",
    "tests/test_menus_jar_cache.py",
    "tests/test_hdf5_writer_survey.py",
    # Admitted in Stage 15 (W72-1): 3 of 8 candidates verified under both
    # QT_QPA_PLATFORM=offscreen and native Windows with the CI-clone blockio plugin (0 failures,
    # 0 skips; offscreen/native wall: test_duplicator 1.49/1.35 s, test_workflows_smoke
    # 2.84/2.81 s, test_cli_scripts 3.21/2.89 s). Rejected: test_menutree (tools/menutree.py:158
    # imports tools/menupopup.py at module level, which calls ctypes.WinDLL("user32") at :236-237
    # and fails collection on Ubuntu/macOS), test_folder_opener (1 skip of 25, a conditional
    # skip), test_generic_dialog_qt (44 of 47 skipped: a font guard, "Dialog 12 not Arial", that
    # Linux/macOS do not satisfy), test_fiji_rows (1 failure, ModuleNotFoundError at line 186,
    # plus 7 skips for no Fiji install), test_stack_window_reference (2 failures: the
    # slider-letter pixel extents depend on the Windows font).
    "tests/test_duplicator.py",
    "tests/test_workflows_smoke.py",
    "tests/test_cli_scripts.py",
    # Admitted in Stage 16 (W79-1): 6 of 6 candidates verified under both
    # QT_QPA_PLATFORM=offscreen and native Windows with the CI-clone blockio plugin (89 passed,
    # 0 failures, 0 skips; per-file native wall 0.59-0.95 s: test_command_survey 8 passed,
    # test_menutree 7, test_gitattributes_lf_pins 2, test_samples_survey 6, test_smfret_reference
    # 23, test_command_effects_join 43). Four earlier rejections were unblocked in Wave 78:
    # test_menutree (Stage 15: module-level WinDLL) by the w78-2 capability guards in
    # menupopup/menutree, test_samples_survey and test_smfret_reference by the w78-3
    # .gitattributes -text/LF pins plus blockio re-verification, and test_command_effects_join
    # (Stage 14: CRLF-sensitive --check, skipif guards) by the w78-3 -text pins with
    # command-effects.a.tsv git-tracked, so its skipif guards are False on a fresh clone.
    "tests/test_command_survey.py",
    "tests/test_menutree.py",
    "tests/test_gitattributes_lf_pins.py",
    "tests/test_samples_survey.py",
    "tests/test_smfret_reference.py",
    "tests/test_command_effects_join.py",
    # Admitted in Stage 17 (W90-1): 11 pure-offline, zero-Qt Batch AG files verified under both
    # QT_QPA_PLATFORM=offscreen and native Windows with the CI-clone blockio plugin (0 failures,
    # 0 skips).
    "tests/test_api_bench_layerb2.py",
    "tests/test_tracking_msd_equivalence.py",
    "tests/test_pipeline_expand_contracts.py",
    "tests/test_pipeline_yaml_malformed.py",
    "tests/test_pipeline_resume_set_contracts.py",
    "tests/test_readers_malformed_headers.py",
    "tests/test_readers_nrrd_edge_cases.py",
    "tests/test_writers_degenerate_inputs.py",
    "tests/test_doctor_diagnostics_edges.py",
    "tests/test_scripting_shim_parity.py",
    "tests/test_morphology3d_degenerate_inputs.py",
    # Admitted in Stage 18 (W96-1): 7 pure-offline, zero-Qt Batch AI files verified under both
    # QT_QPA_PLATFORM=offscreen and native Windows with the CI-clone blockio plugin (0 failures,
    # 0 skips).
    "tests/test_class_census.py",
    "tests/test_deconvolution_degenerate.py",
    "tests/test_classify_degenerate.py",
    "tests/test_auto_threshold_degenerate.py",
    "tests/test_pathology_degenerate.py",
    "tests/test_volumes_degenerate.py",
    "tests/test_analysis3d_degenerate.py",
    # Admitted in Stage 19 (W99-1..W99-5): 5 pure-offline zero-Qt Layer-B degenerate-input
    # suites completing coverage across colocalization, filaments, morphometry, timeseries,
    # fourier, profiling, and spectral; verified under both QT_QPA_PLATFORM=offscreen
    # (--noconftest) and native Windows with w58_7_blockio (448 passed, 0 skips).
    "tests/test_colocalization_degenerate.py",
    "tests/test_filaments_morphometry_degenerate.py",
    "tests/test_timeseries_degenerate.py",
    "tests/test_fourier_degenerate.py",
    "tests/test_profiling_spectral_degenerate.py",
    # Admitted in Stage 20 (W104-1..W104-4, Batch AL): 8 pure-offline zero-Qt Layer-B
    # degenerate-input suites so all 33/33 pyfiji.ext modules have a dedicated zero-Qt suite
    # (30 zero-Qt Layer-B contract/degenerate suites at Stage 20; 36 total across all 33/33
    # pyfiji.ext modules including 4 in Wave 114 and 2 in Wave 115); verified under both
    # QT_QPA_PLATFORM=offscreen (--noconftest -W error::RuntimeWarning) and native Windows
    # with w58_7_blockio (791 passed, 0 skips, < 2.0 s each).
    "tests/test_denoise_degenerate.py",
    "tests/test_samples_degenerate.py",
    "tests/test_optical_flow_degenerate.py",
    "tests/test_registration_degenerate.py",
    "tests/test_segmentation_degenerate.py",
    "tests/test_smlm_degenerate.py",
    "tests/test_stitching_degenerate.py",
    "tests/test_tracking_degenerate.py",
    # Stage 21 (Wave 107): the UI theme engine suite, pure-offline and offscreen-safe.
    "tests/test_theme.py",
    # Stage 22 (Wave 109): the crash logger and error dialog suite, offline and offscreen-safe.
    "tests/test_crash_log.py",
    # Stage 23 (Wave 111): the desktop Log window, error dialog and Dark theming suite (375 -> 376).
    "tests/test_desktop_log_window.py",
    # Stage 24 (Waves 113-115): 4 UI/CLI polish suites, 4 zero-Qt Layer-B contract suites,
    # and 2 zero-Qt API/benchmark suites (376 -> 386; 36 zero-Qt Layer-B suites across 33/33
    # pyfiji.ext modules: 30 at Stage 20 + 4 in Wave 114 + 2 in Wave 115).
    "tests/test_ui_canvas_theme_polish.py",
    "tests/test_ui_live_theme_and_finder.py",
    "tests/test_ui_editor_recorder_polish.py",
    "tests/test_cli_ergonomics_polish.py",
    "tests/test_hyperstack_ops_contract.py",
    "tests/test_ome_display_roundtrip_contract.py",
    "tests/test_batch_and_roi_quant_contract.py",
    "tests/test_line_profile_and_montage_contract.py",
    "tests/test_api_bioimaging_workflows.py",
    "tests/test_api_bench_layerb3.py",
    # Stage 25 (Waves 116-119): 5 fast cross-platform 0-skip suites (386 -> 391):
    # 1 UI polish suite and 4 zero-Qt suites (packaging metadata, Layer-B hardening
    # contract, launch forms, native filedialog). tests/test_menupopup.py stays in Tier-2
    # + check_clauses because its live check diffs Windows popup pixels.
    "tests/test_ui_remaining_windows_polish.py",
    "tests/test_packaging_metadata.py",
    "tests/test_layerb_hardening_contract.py",
    "tests/test_launch_forms.py",
    "tests/test_native_filedialog.py",
    # Stage 26 (Waves 120-123): 9 fast cross-platform 0-skip suites (391 -> 400):
    # 6 zero-Qt suites (verified under offscreen, native Windows, and w58_7_blockio;
    # test_api_docs_coverage uses a clean subprocess zero-Qt check) and 3 UI UX suites.
    "tests/test_was_canceled_properties.py",
    "tests/test_realworld_macro_parity.py",
    "tests/test_interop_contract.py",
    "tests/test_reproducibility_methods_and_cite.py",
    "tests/test_examples_cookbook.py",
    "tests/test_ui_editor_ux.py",
    "tests/test_ui_command_finder_ux.py",
    "tests/test_ui_canvas_dnd_ux.py",
    "tests/test_api_docs_coverage.py",
    # Stage 27 (v0.7.0 closeout, R4 Phase 3): 4 fast cross-platform 0-skip suites (400 -> 404):
    # verified < 3.0 s native/offscreen and clean under w58_7_blockio (116 passed, 0 skips):
    # zero-Qt sample smoke tests, ij_path (--ijpath + ij-fixture), smfret_port_run, and
    # redaction sweep. Excluded after audit: test_conftest_qt_cleanup (6.5 s native),
    # test_fijera_bench (15.5 s), test_prose_pins (12.3 s), test_armed_arm_triage (1 skip
    # without build/ij1src), test_macro_flag_reach (3 skips without build/ij1src),
    # test_static_writers (errors without build/ij1src), test_packaging (1 skip without
    # hatchling in .[dev], 9.0 s), test_scale_dialog (Windows Arial width assertion).
    "tests/test_sample_images_smoke.py",
    "tests/test_ij_path.py",
    "tests/test_smfret_port_run.py",
    "tests/test_redaction.py",
    # Stage 28 (batch/tiers-1-3): 17 pure-offline zero-Qt Tier 1-3 suites (404 -> 421).
    "tests/test_ij_convert.py",
    "tests/test_streaming_io.py",
    "tests/test_scripting_unified.py",
    "tests/test_plugins_coinstall.py",
    "tests/test_display_jupyter.py",
    "tests/test_multiscene_ngff05.py",
    "tests/test_batch_parallel_provenance.py",
    "tests/test_doctor_debugger.py",
    "tests/test_annotations_interop.py",
    "tests/test_single_cell_assay_qc.py",
    "tests/test_optics_tracking.py",
    "tests/test_kernel_speedups_parity.py",
    "tests/test_layerb_scipy_accel.py",
    "tests/test_containers_hpc.py",
    "tests/test_plugin_scaffold.py",
    "tests/test_cli_tiers1_3.py",
    "tests/test_challenger_tiers1_3.py",
    # Stage 29 (batch/hardening-tiers13 + batch/scale-perf-capabilities): 6 pure-offline
    # Layer-B degenerate suites + 1 zero-Qt scale/streaming suite (421 -> 428).
    "tests/test_display_degenerate.py",
    "tests/test_annotations_degenerate.py",
    "tests/test_single_cell_degenerate.py",
    "tests/test_assay_qc_degenerate.py",
    "tests/test_optics_degenerate.py",
    "tests/test_plugin_scaffold_degenerate.py",
    "tests/test_scale_perf_capabilities.py",
    # Stage 30 (batch/wave1-improvements): 4 fast cross-platform 0-skip Wave 1 suites
    # (desktop fixes offscreen-safe, lazy imports/pipeline/CLI + cross-track integration,
    # zero-Qt API/formats/bioimaging suite, zero-Qt CI/typing/packaging; 428 -> 432).
    "tests/test_wave1_desktop.py",
    "tests/test_wave1_pipeline_cli.py",
    "tests/test_wave1_api_formats.py",
    "tests/test_wave1_ci_pack.py",
    # Stage 31 (batch/wave2-improvements): 4 fast cross-platform 0-skip Wave 2 suites
    # (transpiler/SciJava #@/Bio-Formats Ext.*, EDM/MaximumFinder/apply_tiled streaming,
    # desktop interactive tools/ColorPicker/recorder + live YAML export, src/ij Jython
    # idioms/SVG figures/provenance YAML + cross-track integration; 432 -> 436).
    "tests/test_wave2_transpiler_bioformats.py",
    "tests/test_wave2_scale_ram.py",
    "tests/test_wave2_desktop_tools.py",
    "tests/test_wave2_ij_figures_prov.py",
    # Stage 32 (batch/wave3-improvements): 4 fast cross-platform 0-skip zero-Qt Wave 3 suites
    # (3D nuclei/cytoplasm segmentation & serpentine/3D/stage stitching, chunk-aligned Dask /
    # AnnData spatial / SpatialData bridge / npe2 Napari plugin, api.py signature fixes & 8
    # new exports + live cross-track integration, parallel batch-gate sharding & test helpers;
    # 436 -> 440).
    "tests/test_wave3_seg_stitch_3d.py",
    "tests/test_wave3_interop.py",
    "tests/test_wave3_api_polish.py",
    "tests/test_wave3_arch_ci.py",
    # Stage 33 (batch/v0.7.0-rc): 4 fast cross-platform 0-skip v0.7.0 hardening suites
    # (YAML block scalars / src/ij fixes / mypy+numpy / napari wheel check, AboutBox bare-install
    # fallback & SUBTYPE_TEXT overlays, macro_to_python 240/240 strict spec.check() parity
    # [fast 38-macro slice under CI `-m "not slow"`], and v0.7.0 doc consistency; 440 -> 444).
    "tests/test_v070_hardening_core.py",
    "tests/test_v070_aboutbox.py",
    "tests/test_v070_transpiler_parity.py",
    "tests/test_v070_docs_consistency.py",
    # Stage 34 (Wave 2B/2C): 2 fast cross-platform 0-skip suites (`test_p0_core_p1_sprint.py`,
    # `test_recorded_defaults.py`; `test_cause_bounds.py` intentionally stays in Tier-2 because
    # it fails 15 tests when `build/ij1src` is absent on CI runners) plus 5 Wave 1 and 2 Wave 2
    # suites (444 -> 453).
    "tests/test_p0_core_p1_sprint.py",
    "tests/test_recorded_defaults.py",
    "tests/test_wave1_security_and_rgb_ome.py",
    "tests/test_wave1b_science_and_ij_speed.py",
    "tests/test_wave1c_release_and_plugins.py",
    "tests/test_wave1d_hpc_cli.py",
    "tests/test_wave1d_ui_shiboken.py",
    "tests/test_wave2b_ci_velocity_and_conftest.py",
    "tests/test_wave2c_api_ext_parity_and_common.py",
    # Stage 35 (batch/boost-waves-1-4 Waves 3A-4D): 8 fast cross-platform 0-skip suites
    # (src/ij Jython parity, Layer-A vectorization & GA16/RGBA16/int8 codecs, Layer-B
    # virtual/sharded OME-NGFF v0.5 & sparse tracking, Layer-A rendering & UI polish,
    # 3D Lee skeletonization & SWC I/O, BaSiC shading & 3D astigmatic SMLM, runnable
    # YAML pipelines & narrative guides, and cardinal 90/270-deg TextRoi & vertical
    # ScaleBar; 453 -> 461; test_cause_bounds.py remains in Tier-2 because it depends
    # on build/ij1src).
    "tests/test_wave3a_ij_parity.py",
    "tests/test_wave3b_vectorize_and_codecs.py",
    "tests/test_wave3c_scale_virtual_sharding.py",
    "tests/test_wave3d_rendering_and_ui.py",
    "tests/test_wave4a_skeleton3d_swc.py",
    "tests/test_wave4b_basic_and_smlm3d.py",
    "tests/test_wave4c_examples_and_guides.py",
    "tests/test_wave4d_vertical_scale_bar.py",
)


_YAML_KEY = r"(?:[A-Za-z_][A-Za-z0-9_.-]*|\"[^\"]*\"|'[^']*')"
_YAML_TOP_KEY_RE = re.compile(rf"^{_YAML_KEY}:(?:\s|$)")
_YAML_MAP_KEY_RE = re.compile(rf"^\s*{_YAML_KEY}:(?:\s|$)")
_YAML_BLOCK_HEADER_RE = re.compile(
    rf"^(\s*)(- +)?{_YAML_KEY}:\s*[|>](?:[+-]\d*|\d+[+-]?)?\s*(?:#.*)?$"
)


def _validate_yaml_stdlib(text: str) -> None:
    """Deterministic zero-dependency YAML structural checks for GitHub workflow files."""
    lines = text.splitlines()
    assert lines, "workflow is empty"
    block_indent: int | None = None  # key indent of the open block scalar, if any
    for idx, line in enumerate(lines, start=1):
        assert "\t" not in line, f"tab indentation in workflow line {idx}: {line!r}"
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            assert _YAML_TOP_KEY_RE.match(line), (
                f"column-0 line {idx} is not a top-level mapping key: {line!r}"
            )
        if block_indent is not None:
            if indent > block_indent:
                continue  # block scalar content
            assert stripped.startswith("- ") or stripped == "-" or _YAML_MAP_KEY_RE.match(line), (
                f"line {idx} dedents out of a block scalar without being a key or item: {line!r}"
            )
            block_indent = None
        else:
            assert indent % 2 == 0 or indent > 6, (
                f"unexpected odd top-level indentation ({indent}) at line {idx}: {line!r}"
            )
        header = _YAML_BLOCK_HEADER_RE.match(line)
        if header:
            block_indent = len(header.group(1)) + len(header.group(2) or "")

    top_keys = {
        line.split(":", 1)[0].strip()
        for line in lines
        if line and not line.startswith(" ") and not line.startswith("#") and ":" in line
    }
    assert {"name", "on", "jobs"}.issubset(top_keys), f"missing top-level YAML keys: {top_keys}"


def _validate_yaml_structure(
    text: str, *, required_jobs: tuple[str, ...] = ("test", "packaging")
) -> None:
    """Validate YAML structure with PyYAML if installed, plus deterministic stdlib checks."""
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        yaml = None

    if yaml is not None:
        parsed = yaml.safe_load(text)
        assert isinstance(parsed, dict)
        assert "jobs" in parsed and isinstance(parsed["jobs"], dict)
        for job in required_jobs:
            assert job in parsed["jobs"], f"missing job {job!r}"

    _validate_yaml_stdlib(text)


def test_all_workflows_parse_cleanly() -> None:
    """Every `.github/workflows/*.yml` passes the structural validator (ci.yml needs its jobs)."""
    files = sorted(CI_WORKFLOW.parent.glob("*.yml"))
    names = {p.name for p in files}
    assert {"ci.yml", "ij-conformance.yml", "release.yml"} <= names
    for path in files:
        required = ("test", "packaging") if path.name == "ci.yml" else ()
        _validate_yaml_structure(path.read_text(encoding="utf-8"), required_jobs=required)


def test_yaml_validator_rejects_block_scalar_dedent_regressions() -> None:
    """Reproduces the ci.yml:653 regression (column-0 and shallow non-key dedent in `run: |`)."""
    bad_col0 = (
        "name: x\n"
        "on: push\n"
        "jobs:\n"
        "  test:\n"
        "    steps:\n"
        "      - run: |\n"
        "          printf 'a\n"
        'run("b");\n'
        "' > snippet.ijm\n"
    )
    with pytest.raises(AssertionError, match="column-0"):
        _validate_yaml_stdlib(bad_col0)

    bad_dedent = (
        "name: x\n"
        "on: push\n"
        "jobs:\n"
        "  test:\n"
        "    steps:\n"
        "      - run: |\n"
        "          printf 'a\n"
        "        bare_continuation_line\n"
    )
    with pytest.raises(AssertionError, match="dedents out of a block scalar"):
        _validate_yaml_stdlib(bad_dedent)

    good = bad_col0.split("          printf")[0] + "          printf 'a' > snippet.ijm\n"
    _validate_yaml_structure(good, required_jobs=())


def test_ci_workflow_exists_uses_lf_and_parses_cleanly() -> None:
    """`.github/workflows/ci.yml` exists, uses LF line endings, and covers the full cross-platform matrix."""
    assert CI_WORKFLOW.is_file(), f"missing {CI_WORKFLOW}"
    raw = CI_WORKFLOW.read_bytes()
    assert b"\r\n" not in raw, ".github/workflows/ci.yml must use LF line endings"
    text = raw.decode("utf-8")

    _validate_yaml_structure(text)

    # Triggers: push to main, pull_request, workflow_dispatch
    assert "push:" in text and "main" in text
    assert "pull_request:" in text
    assert "workflow_dispatch:" in text

    # Cross-platform OS matrix + Python 3.10 and 3.12 + fail-fast: false
    for os_label in ("ubuntu-latest", "macos-latest", "windows-latest"):
        assert os_label in text, f"ci.yml missing matrix OS {os_label}"
    for py_ver in ("3.10", "3.12"):
        assert re.search(rf'["\']?{re.escape(py_ver)}["\']?', text), (
            f"ci.yml missing Python version {py_ver}"
        )
    assert "fail-fast: false" in text

    # Ubuntu headless Qt + Liberation Sans packages & offscreen platform on non-Windows
    for pkg in ("libegl1", "libxkbcommon0", "libdbus-1-3", "fonts-liberation"):
        assert pkg in text, f"ci.yml missing Ubuntu dependency {pkg}"
    assert "QT_QPA_PLATFORM=offscreen" in text

    # Workflow scoreboard check delegated to the strict validator + Tier-1 fast pytest suite
    assert "workflows/run.py" in text
    assert "workflows/validate_scoreboard.py" in text
    assert "wrong != 0 or error != 0 or absent != 0" not in text
    assert '-m "not slow"' in text
    for test_path in EXPECTED_TIER1_FAST_TESTS:
        assert test_path in text, f"ci.yml missing Tier-1 fast test {test_path}"

    # Dedicated packaging job on windows-latest checking build_onefolder.py --check and wheel contents
    assert "packaging:" in text
    assert "packaging/build_onefolder.py --check" in text
    assert "pip wheel --no-deps" in text
    for wheel_entry in (
        "fijera/__init__.py",
        "fijera/__main__.py",
        "pyfiji/licenses/NOTICE.md",
        "pyfiji/licenses/LGPL-3.0.txt",
        "pyfiji/licenses/GPL-3.0.txt",
        "pyfiji/licenses/OFL-1.1.txt",
        "pyfiji/__init__.py",
        "ij/__init__.py",
    ):
        assert wheel_entry in text, f"ci.yml packaging verification missing {wheel_entry}"


def test_tier1_option_runs_exactly_ci_fast_tier(pytestconfig) -> None:
    """`pytest --tier1` (tests/conftest.py) keeps CI's Tier-1 files and skips every other test file."""
    conftest_path = (REPO_ROOT / "tests" / "conftest.py").resolve()
    conftest = next(
        plugin for plugin in pytestconfig.pluginmanager.get_plugins()
        if getattr(plugin, "__file__", None) and pathlib.Path(plugin.__file__).resolve() == conftest_path
    )
    files = conftest.tier1_files()
    ci_text = CI_WORKFLOW.read_text(encoding="utf-8")
    assert {"test_provenance.py", "test_api.py", "test_crossplat_ci.py"} <= files
    # Wave 14 admission: every expected Tier-1 path is in the conftest-derived set. The floor
    # (not `== 172`) lets later admissions land without breaking this check.
    assert {path.removeprefix("tests/") for path in EXPECTED_TIER1_FAST_TESTS} <= files
    # Clean-clone & 3-OS CI audit (2026-12-18) pruned 16 files from 381 -> 365:
    # 5 unguarded build/ij1src readers (test_printer, test_commands, test_fft,
    # test_non_blocking_dialogs, test_search_row), 4 online build/samples fetchers
    # (test_composite_image, test_dicom, test_roi_bounds, test_roi_decoder), and
    # 7 Windows/x86-64-JDK-specific oracle suites (test_avi_reader, test_directory_chooser,
    # test_file_field, test_gaussian_blur, test_image_math, test_image_calculator,
    # test_filters3d). All 16 stay in Tier-2.
    # Stage 20 (Batch AL, Waves 103-105) admitted 8 pure-offline zero-Qt Layer-B
    # degenerate-input suites (365 -> 373), so all 33/33 pyfiji.ext modules have a zero-Qt suite.
    # Stage 21 (Wave 107) admitted the UI theme engine suite (373 -> 374).
    # Stage 22 (Wave 109) admitted the crash logger suite (374 -> 375).
    # Stage 23 (Wave 111) admitted the desktop Log window suite (375 -> 376).
    # Stage 24 (Waves 113-115) admitted 10 fast suites (376 -> 386; 36 zero-Qt Layer-B
    # contract/degenerate/benchmark suites across all 33/33 pyfiji.ext modules:
    # 30 at Stage 20 + 4 in Wave 114 + 2 in Wave 115).
    # Stage 25 (Waves 116-119) admitted 5 fast cross-platform 0-skip suites (386 -> 391).
    # Stage 26 (Waves 120-123) admitted 9 fast cross-platform 0-skip suites (391 -> 400).
    # Stage 27 (v0.7.0 closeout, R4 Phase 3) admitted 4 fast cross-platform 0-skip suites (400 -> 404).
    # Stage 28 (batch/tiers-1-3) admitted 17 pure-offline zero-Qt Tier 1-3 suites (404 -> 421).
    # Stage 29 (batch/hardening-tiers13 + batch/scale-perf-capabilities) admitted 6 pure-offline
    # Layer-B degenerate suites + 1 zero-Qt scale/streaming suite (421 -> 428).
    # Stage 30 (batch/wave1-improvements) admitted 4 fast cross-platform Wave 1 suites (428 -> 432).
    # Stage 31 (batch/wave2-improvements) admitted 4 fast cross-platform Wave 2 suites (432 -> 436).
    # Stage 32 (batch/wave3-improvements) admitted 4 fast cross-platform zero-Qt Wave 3 suites (436 -> 440).
    # Stage 33 (batch/v0.7.0-rc) admitted 4 fast cross-platform v0.7.0 hardening suites under `-m "not slow"` (440 -> 444).
    # Stage 34 (Wave 2B/2C) admitted 2 fast cross-platform suites + 7 Wave 1/2 suites (444 -> 453).
    # Stage 35 (batch/boost-waves-1-4 Waves 3A-4D) admitted 8 fast cross-platform suites (453 -> 461).
    assert len(files) >= 461, f"Tier-1 admission shrank to {len(files)} files"
    assert "test_cause_bounds.py" not in files, (
        "test_cause_bounds.py depends on build/ij1src and must remain in Tier-2"
    )
    tier1_block = re.search(
        r'-m "not slow"\s*\\\n((?:\s+tests/test_\S+(?:\s*\\)?\n)+)', ci_text
    )
    assert tier1_block is not None, "could not locate Tier-1 pytest file list in ci.yml"
    listed_paths = re.findall(r"tests/test_\S+", tier1_block.group(1))
    assert len(listed_paths) == len(set(listed_paths)), (
        "ci.yml Tier-1 pytest file list contains duplicate entries"
    )
    for name in files:
        assert (REPO_ROOT / "tests" / name).is_file(), f"ci.yml lists a missing test file: {name}"
        assert f"tests/{name}" in ci_text

    class _Config:
        def __init__(self, tier1: bool) -> None:
            self.tier1 = tier1

        def getoption(self, name, default=None):
            assert name == "--tier1"
            return self.tier1

    listed = REPO_ROOT / "tests" / "test_provenance.py"
    unlisted = next(p for p in sorted((REPO_ROOT / "tests").glob("test_*.py")) if p.name not in files)
    assert conftest.pytest_ignore_collect(listed, _Config(True)) is None
    assert conftest.pytest_ignore_collect(unlisted, _Config(True)) is True
    assert conftest.pytest_ignore_collect(unlisted, _Config(False)) is None
    assert conftest.pytest_ignore_collect(REPO_ROOT / "tests" / "conftest.py", _Config(True)) is None


def test_ofl_1_1_license_file_and_notice_md_reference() -> None:
    """`licenses/OFL-1.1.txt` ships with the verbatim SIL OFL 1.1 text and is linked from `licenses/NOTICE.md`."""
    assert OFL_LICENSE.is_file(), f"missing {OFL_LICENSE}"
    raw_ofl = OFL_LICENSE.read_bytes()
    assert b"\r\n" not in raw_ofl, "licenses/OFL-1.1.txt must use LF line endings"
    ofl_text = raw_ofl.decode("utf-8")

    assert "SIL OPEN FONT LICENSE" in ofl_text
    assert "Version 1.1 - 26 February 2007" in ofl_text
    for section in (
        "PREAMBLE",
        "DEFINITIONS",
        "PERMISSION & CONDITIONS",
        "TERMINATION",
        "DISCLAIMER",
        "THE FONT SOFTWARE IS PROVIDED \"AS IS\"",
    ):
        assert section in ofl_text, f"OFL-1.1.txt missing required section {section!r}"

    assert NOTICE_MD.is_file(), f"missing {NOTICE_MD}"
    raw_notice = NOTICE_MD.read_bytes()
    assert b"\r\n" not in raw_notice, "licenses/NOTICE.md must use LF line endings"
    notice_text = raw_notice.decode("utf-8")

    assert "## Liberation Sans" in notice_text
    assert "[OFL-1.1.txt](OFL-1.1.txt)" in notice_text
    assert "has not yet needed to" not in notice_text


def test_ui_fonts_cross_platform_fallback_chain_and_resolution(tmp_path: pathlib.Path, app) -> None:
    """`pyfiji.ui.fonts` resolves Arial when present and falls back to Liberation Sans -> DejaVu Sans -> SansSerif."""
    assert ui_fonts.fallback_families() == (
        "Arial",
        "Liberation Sans",
        "DejaVu Sans",
        "SansSerif",
    )
    assert ui_fonts.fallback_families("Arial") == (
        "Arial",
        "Liberation Sans",
        "DejaVu Sans",
        "SansSerif",
    )
    assert ui_fonts.fallback_families("Helvetica")[0] == "Helvetica"
    assert "Liberation Sans" in ui_fonts.fallback_families("Helvetica")

    # 1. Windows / macOS where Arial is installed: resolves to Arial
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["DejaVu Sans", "Liberation Sans", "Arial"],
    ) == "Arial"

    # 2. Linux where Arial is absent and Liberation Sans is installed: resolves to Liberation Sans
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["Bitstream Vera Sans", "Liberation Sans", "DejaVu Sans"],
    ) == "Liberation Sans"

    # 3. Case-insensitive match
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["liberation sans"],
    ) == "liberation sans"

    # 4. Neither Arial nor Liberation Sans installed, but DejaVu Sans present
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["DejaVu Sans", "FreeSans"],
    ) == "DejaVu Sans"

    # 5. Last-resort fallback to SansSerif when none of the physical faces exist
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["UnrelatedFont"],
    ) == "SansSerif"

    # 6. Bundled LiberationSans-*.ttf discovery in a future pyfiji/fonts/ directory
    fonts_dir = tmp_path / "fonts"
    fonts_dir.mkdir()
    reg_ttf = fonts_dir / "LiberationSans-Regular.ttf"
    bold_ttf = fonts_dir / "LiberationSans-Bold.ttf"
    other_file = fonts_dir / "README.txt"
    reg_ttf.write_bytes(b"placeholder-ttf-regular")
    bold_ttf.write_bytes(b"placeholder-ttf-bold")
    other_file.write_bytes(b"notes")

    discovered = ui_fonts.discover_bundled_font_files(fonts_dir)
    assert discovered == (bold_ttf, reg_ttf)
    assert ui_fonts.discover_bundled_font_files(tmp_path / "nonexistent") == ()

    # When available_families is empty but bundled LiberationSans-*.ttf exists in fonts_dir,
    # resolve_ui_family discovers Liberation Sans cleanly.
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=(),
        fonts_dir=fonts_dir,
    ) == "Liberation Sans"

    # 7. Default OS resolution on the live system preserves ij_font behavior on Windows/macOS
    #    and falls back cleanly to Liberation Sans / DejaVu Sans / SansSerif on Linux without Arial.
    live_resolved = ui_fonts.resolve_ui_family()
    assert live_resolved in ui_fonts.CROSSPLAT_FALLBACK_FAMILIES
    f = ui_fonts.ij_font(15)
    assert QFontInfo(f).pixelSize() == 15
    if live_resolved == "Arial":
        assert list(f.families()) == list(ij1_fonts.UI_FONT_FAMILIES)
    else:
        assert f.families()[0] == live_resolved
        assert list(f.families()) == [
            live_resolved,
            *[fam for fam in ui_fonts.fallback_families() if fam != live_resolved],
        ]


def test_formats_zarr_job_and_bare_tier1_install_purity() -> None:
    """`formats-zarr` covers zarr 2 and 3; the ordinary test/headless jobs never install optional readers."""
    text = CI_WORKFLOW.read_text(encoding="utf-8")
    start = text.index("\n  formats-zarr:\n")
    end = text.index("\n  packaging:\n")
    zarr_job = text[start:end]
    assert '"zarr>=2.16,<3"' in zarr_job and '"zarr>=3,<4"' in zarr_job
    assert "fail-fast: false" in zarr_job
    assert 'pip install "${{ matrix.zarr-spec }}"' in zarr_job
    assert "tests/test_ome_zarr_writer.py" in zarr_job
    assert "tests/test_zarr_reader_integrity.py" in zarr_job
    test_job = text[text.index("\n  test:\n"):start]
    headless_job = text[text.index("\n  headless:\n"):]
    for job in (test_job, headless_job):
        for line in job.splitlines():
            if "pip install" in line:
                assert not re.search(r"\b(zarr|nd2|czifile|readlif)\b", line), line


def test_ci_and_conformance_workflows_declare_read_permissions_and_fijera_labels() -> None:
    """CI and ij-conformance declare top-level `permissions: contents: read`; CI uses Fijera labels."""
    for rel in (".github/workflows/ci.yml", ".github/workflows/ij-conformance.yml"):
        wf = REPO_ROOT / rel
        raw = wf.read_bytes()
        assert b"\r\n" not in raw, f"{rel} must use LF line endings"
        text = raw.decode("utf-8")
        top_perms = re.search(r"^permissions:\n((?:  .*\n)+)", text, re.M)
        assert top_perms is not None, f"{rel} missing top-level permissions block"
        assert "contents: read" in top_perms.group(1), f"{rel} missing contents: read"
        assert "write" not in top_perms.group(1), f"{rel} grants top-level write permission"

    ci_text = CI_WORKFLOW.read_text(encoding="utf-8")
    assert "Install PyFiji" not in ci_text
