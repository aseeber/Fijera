"""Offline diagnostics against representative raw conformance rows."""
import json
from copy import deepcopy
from pathlib import Path

import pytest

from benchmarks.ij_conformance_diagnostics import analyze_raw_report, main

_GATED_MISSING = 'Macro Error: "GatedCells" table not found in line 33'
_GATED_SELECTION = 'Table . setSelection ( 0 , 2 , "GatedCells" <)> ;'
# Committed copy of the frozen W11 case 62 error evidence (ij-raw.json).
_FROZEN_62_ERROR = {
    "id": "62_nonblocking_dialog_cell_gating",
    "classification": "OTHER_ERROR",
    "ij1_err": "IJ1_ERROR: stderr: " + _GATED_MISSING,
    "ij1_rc": 0,
    "ij1_interp_was_error": False,
    "ij1_error_reasons": ["stderr: " + _GATED_MISSING],
    "ij1_stderr_head": _GATED_MISSING + "\n \n" + _GATED_SELECTION,
    "pyfiji_errors": [],
}
_FROZEN_RAW = Path("F:/PyFiji/.scratch/travel-591b541a/frozen-w11/ij-raw.json")


@pytest.mark.parametrize(("case_id", "reasons", "bucket", "source", "explains"), [
    ("44_ome_tiff_hyperstack_roundtrip",
     ["File not found: exported_hyper.ome.tif", "stdout: java.lang.NullPointerException"],
     "bioformats_export_dialog", "Wave 8.5", "Exporter.java:332"),
    ("48_auto_threshold_batch_comparison",
     ["stdout: Intermodes Threshold not found after 10000 iterations."],
     "threshold_option_fallback", "Wave 5", "MinError(I)"),
    ("58_hyperstack_multichannel_zproj_ome",
     ["File not found: hyper_3x4_out.ome.tif", "stdout: java.lang.NullPointerException"],
     "bioformats_export_dialog", "Wave 8.5", "downstream symptom"),
    ("62_nonblocking_dialog_cell_gating", ["stdout: Exception Details:"],
     "nonblocking_dialog_verifier", "Wave 8.3", "Table.setSelection"),
    ("70_zstack_units_profile_table_clip",
     ["ij.macro.Functions.copyResults(Functions.java:5080)", "No results"],
     "results_window_guard", "Wave 8.5", "six table rows"),
    ("78_hyperstack_calibration_units_batch",
     ["File not found: cal_hyper_78.ome.tif", "stdout: java.lang.NullPointerException"],
     "bioformats_export_dialog", "Wave 8.5", "Bio-Formats"),
    ("79_string_format_checksum_ij_utils", ["stdout: Exception Details:"],
     "nonblocking_dialog_verifier", "Wave 8.3", "VerifyError"),
    ("88_print_to_window_commands_report",
     ["ij.macro.Functions.printToWindow(Functions.java:3699)", "Window not found"],
     "report_text_window", "Wave 8.5", "report TextWindow"),
    ("123_histogram_stack_rgb_and_table",
     ["No histogram window", "stdout: java.lang.NullPointerException"],
     "histogram_dialog", "Wave 8.5", "Histogram.java:131"),
    ("134_macro_call_and_exec_external",
     ["java.lang.NullPointerException :: ij.IJ.setTool(IJ.java:1694)"],
     "toolbar_unavailable", "Wave 8.5", "before the macro reaches exec()"),
    ("142_rgb48_compressed_tiff_multipage",
     ["stdout: java.util.zip.DataFormatException: incorrect header check"],
     "compressed_rgb48_page_positioning", "Wave 8.4", "valid compressed strips"),
    ("145_channel_arranger_reorder_ratio", ["stdout: java.lang.NullPointerException"],
     "channel_arranger_dialog", "Wave 8.3", "3,456 pixels"),
    ("154_avi_reader_writer_mjpg_yuv_codecs",
     ["There are no images open", "stdout: java.lang.NullPointerException"],
     "avi_reader_dialog", "Wave 8.4", "YUY2 and MJPG"),
    ("157_folder_opener_mixed_depth_stack",
     ["There are no images open", "stdout: java.lang.IndexOutOfBoundsException: Index: 2, Size: 2"],
     "folder_opener_directory_field", "Wave 8.3", "Registering Dir"),
    ("162_include_helper_library_macro_runner",
     ['Include file not found:\n"bundle_162.ijm"', "Index (1) out of 0-0 range"],
     "macro_include_semantics", "Wave 8.4", "preserves the delimiters"),
    ("165_multiband_awt_channel_split_normalize",
     ["Unsupported format or file not found:\n/fixtures/mb4_165.mb4"],
     "fijera_registered_mb4_reader", "Wave 8.4", "Java ImageIO"),
])
def test_other_error_diagnoses(case_id, reasons, bucket, source, explains):
    row = {"id": case_id, "classification": "OTHER_ERROR", "ij1_error_reasons": reasons}
    diagnostics = analyze_raw_report({"rows": [row]})["diagnostics"]
    case, = diagnostics["cases"]
    finding, = case["findings"]
    assert case["id"] == case_id
    assert case["classification"] == "OTHER_ERROR"
    assert case["evidence"]["ij1_error_reasons"] == reasons
    assert finding["bucket"] == bucket
    assert finding["source"].startswith(source)
    assert explains in finding["explanation"]
    assert diagnostics["summary"]["OTHER_ERROR"] == {
        "count": 1, "groups": {bucket: {"count": 1, "case_ids": [case_id]}},
    }
    if case_id.startswith(("62_", "79_")):
        assert "VerifyError" not in str(case["evidence"])
        assert "External Wave 8.3" in finding["explanation"]


@pytest.mark.parametrize(("case_id", "metrics", "bucket", "explains"), [
    ("74_show_info_overlay_selectable_threads",
     ["info1_open", "info2_open", "threads_open", "win_cnt"],
     "overlay_text_window_observability", "TextWindow"),
    ("76_avi_hyperstack_overlay_export", ["png_bytes"],
     "compressed_avi_file_size", "encoded PNG-in-AVI file length"),
    ("79_string_format_checksum_ij_utils", ["ver_ok"],
     "runtime_version_check", "0.5.0"),
    ("141_exif_orientation_jpeg_pipeline", ["h6", "h8", "tl3_g", "tl6_b", "tl8_g", "w6", "w8"],
     "exif_reader_availability", "Exif_Reader"),
    ("150_concatenator_hyperstack_and_timestamp", ["m1", "m2"],
     "timestamp_text_rasterization", "antialiased SansSerif"),
    ("167_introspection_is_builtins_and_getinfo", ["caps", "log_ok", "win_title"],
     "environment_introspection", "Caps Lock"),
])
def test_nonportable_comparisons(case_id, metrics, bucket, explains):
    details = [f"{metric}: py=1 ij1=0 (abs=1, rel=100.0000%)" for metric in metrics]
    row = {"id": case_id, "classification": "DIVERGENCE_BUG", "diff_detail": details,
           "n_diff_abs": len(details), "n_diff_rel": len(details)}
    diagnostics = analyze_raw_report({"rows": [row]})["diagnostics"]
    case, = diagnostics["cases"]
    finding, = case["findings"]
    assert case["classification"] == "DIVERGENCE_BUG"
    assert case["evidence"]["diff_detail"] == details
    assert finding["bucket"] == bucket
    assert explains in finding["explanation"]
    assert diagnostics["summary"]["DIVERGENCE_BUG"] == {
        "count": 1, "groups": {bucket: {"count": 1, "case_ids": [case_id]}},
    }


@pytest.mark.parametrize(("classification", "fields", "expected"), [
    ("OTHER_ERROR", {"ij1_err": None, "ij1_error_reasons": [], "ij1_stderr_head": " "},
     "missing_evidence"),
    ("OTHER_ERROR", {"ij1_error_reasons": ["stdout: java.lang.NullPointerException"]},
     "unclassified"),
    ("OTHER_ERROR", {"ij1_error_reasons": ["File not found: unrelated.png"]}, "unclassified"),
    ("OTHER_ERROR", {"ij1_rc": 9}, "unclassified"),
    ("OTHER_ERROR", {"ij1_interp_was_error": True}, "unclassified"),
    ("DIVERGENCE_BUG", {"diff_detail": None, "n_diff_abs": 1}, "missing_evidence"),
    ("DIVERGENCE_BUG", {"diff_detail": ["pixels: py=7 ij1=3"]}, "unclassified"),
    ("DIVERGENCE_BUG", {"py_only_metrics": ["pixels"]}, "unclassified"),
])
def test_missing_and_unknown_evidence(classification, fields, expected):
    case_id = ("44_ome_tiff_hyperstack_roundtrip" if classification == "OTHER_ERROR"
               else "76_avi_hyperstack_overlay_export")
    row = {"id": case_id, "classification": classification, **fields}
    case, = analyze_raw_report({"rows": [row]})["diagnostics"]["cases"]
    assert case["status"] == expected
    assert [finding["bucket"] for finding in case["findings"]] == [expected]


def test_generic_exception_for_an_unrelated_case_does_not_inherit_wave_finding():
    row = {"id": "unknown_dialog", "classification": "OTHER_ERROR",
           "ij1_error_reasons": ["stdout: Exception Details:"]}
    case, = analyze_raw_report({"rows": [row]})["diagnostics"]["cases"]
    assert case["status"] == "unclassified"
    assert case["findings"][0]["source"] == "raw report"


def test_known_error_with_additional_ij1_and_pyfiji_errors_is_mixed():
    case_id = "145_channel_arranger_reorder_ratio"
    row = {"id": case_id, "classification": "OTHER_ERROR",
           "ij1_err": "IJ1_ERROR: stdout: java.lang.NullPointerException",
           "ij1_error_reasons": [
               "stdout: java.lang.NullPointerException", "JVM exit code 9",
           ],
           "ij1_rc": 9, "pyfiji_errors": ["fixture unavailable"]}
    diagnostics = analyze_raw_report({"rows": [row]})["diagnostics"]
    case, = diagnostics["cases"]
    assert case["status"] == "mixed"
    assert case["evidence"]["pyfiji_errors"] == ["fixture unavailable"]
    summary = diagnostics["summary"]["OTHER_ERROR"]
    assert summary["count"] == 1
    assert summary["groups"] == {
        bucket: {"count": 1, "case_ids": [case_id]}
        for bucket in ("channel_arranger_dialog", "unclassified", "pyfiji_error")
    }


def test_gated_cells_selection_after_nonblocking_construction():
    message = 'Macro Error: "GatedCells" table not found in line 33'
    row = {"id": "62_nonblocking_dialog_cell_gating", "classification": "OTHER_ERROR",
           "ij1_err": "IJ1_ERROR: stderr: " + message,
           "ij1_error_reasons": ["stderr: " + message],
           "ij1_stderr_head": message + '\nTable . setSelection ( 0 , 2 , "GatedCells" <)> ;'}
    case, = analyze_raw_report({"rows": [row]})["diagnostics"]["cases"]
    assert case["status"] == "table_selection_text_window"
    finding, = case["findings"]
    assert "Table.setSelection" in finding["explanation"]
    assert "TextWindow" in finding["explanation"]


def test_gated_cells_without_stderr_head_is_unclassified():
    row = {"id": "62_nonblocking_dialog_cell_gating", "classification": "OTHER_ERROR",
           "ij1_error_reasons": ["stderr: " + _GATED_MISSING]}
    case, = analyze_raw_report({"rows": [row]})["diagnostics"]["cases"]
    assert case["status"] == "unclassified"
    assert [f["bucket"] for f in case["findings"]] == ["unclassified"]


def test_gated_cells_table_update_in_stderr_is_not_selection_evidence():
    row = {"id": "62_nonblocking_dialog_cell_gating", "classification": "OTHER_ERROR",
           "ij1_error_reasons": ["stderr: " + _GATED_MISSING],
           "ij1_stderr_head": _GATED_MISSING + '\nTable . update ( "GatedCells" ) ;'}
    case, = analyze_raw_report({"rows": [row]})["diagnostics"]["cases"]
    assert case["status"] == "unclassified"
    assert [f["bucket"] for f in case["findings"]] == ["unclassified"]


def test_gated_cells_setselection_outside_stderr_head_is_not_enough():
    row = {"id": "62_nonblocking_dialog_cell_gating", "classification": "OTHER_ERROR",
           "ij1_error_reasons": ["stderr: " + _GATED_MISSING, "stderr: " + _GATED_SELECTION]}
    case, = analyze_raw_report({"rows": [row]})["diagnostics"]["cases"]
    assert case["status"] == "unclassified"
    assert [f["bucket"] for f in case["findings"]] == ["unclassified"]


def test_gated_cells_mixed_with_unrelated_error_stays_unclassified():
    row = {**_FROZEN_62_ERROR,
           "ij1_error_reasons": _FROZEN_62_ERROR["ij1_error_reasons"]
           + ["stdout: java.lang.NullPointerException"]}
    case, = analyze_raw_report({"rows": [row]})["diagnostics"]["cases"]
    assert case["status"] == "mixed"
    assert [f["bucket"] for f in case["findings"]] == [
        "table_selection_text_window", "unclassified",
    ]


def test_gated_cells_committed_frozen_w11_evidence_classifies():
    case, = analyze_raw_report({"rows": [_FROZEN_62_ERROR]})["diagnostics"]["cases"]
    assert case["status"] == "table_selection_text_window"


@pytest.mark.skipif(not _FROZEN_RAW.is_file(), reason="frozen W11 raw report not present")
def test_gated_cells_frozen_w11_report_matches_committed_fixture():
    rows = json.loads(_FROZEN_RAW.read_text(encoding="utf-8"))["rows"]
    frozen, = [row for row in rows if row.get("id") == _FROZEN_62_ERROR["id"]]
    assert {key: frozen.get(key) for key in _FROZEN_62_ERROR} == _FROZEN_62_ERROR
    case, = analyze_raw_report({"rows": [frozen]})["diagnostics"]["cases"]
    assert case["status"] == "table_selection_text_window"


def test_nonblocking_diagnostics_do_not_explain_unrelated_evidence():
    rows = [
        {"id": "62_nonblocking_dialog_cell_gating", "classification": "OTHER_ERROR",
         "ij1_error_reasons": ['"Other" table not found']},
        {"id": "79_string_format_checksum_ij_utils", "classification": "DIVERGENCE_BUG",
         "diff_detail": ["ver_ok: py=1 ij1=0", "rem: py=2 ij1=3"]},
    ]
    selection, version = analyze_raw_report({"rows": rows})["diagnostics"]["cases"]
    assert selection["status"] == "unclassified"
    assert version["status"] == "mixed"
    assert [f["bucket"] for f in version["findings"]] == ["runtime_version_check", "unclassified"]


def test_verifier_failure_and_version_difference_are_independent():
    row = {"id": "79_string_format_checksum_ij_utils", "classification": "OTHER_ERROR",
           "ij1_err": "IJ1_ERROR: stdout: Exception Details:",
           "diff_detail": ["ver_ok: py=1 ij1=0 (abs=1, rel=100.0000%)"]}
    case, = analyze_raw_report({"rows": [row]})["diagnostics"]["cases"]
    assert case["status"] == "mixed"
    verifier, version = case["findings"]
    assert verifier["bucket"] == "nonblocking_dialog_verifier"
    assert version["bucket"] == "runtime_version_check"
    assert "1.54p99" in version["explanation"]


@pytest.mark.parametrize("changes", [
    {"diff_detail": ["png_bytes: py=5636 ij1=5240", "ov_g: py=255 ij1=0"], "n_diff_abs": 2},
    {"diff_detail": ["png_bytes: py=5636 ij1=5240"], "n_diff_abs": 2},
    {"diff_detail": ["png_bytes: py=5636 ij1=5240"], "ij1_only_metrics": ["unexpected"]},
])
def test_known_comparison_does_not_explain_other_metric_changes(changes):
    row = {"id": "76_avi_hyperstack_overlay_export", "classification": "DIVERGENCE_BUG", **changes}
    case, = analyze_raw_report({"rows": [row]})["diagnostics"]["cases"]
    assert case["status"] == "mixed"
    assert [finding["bucket"] for finding in case["findings"]] == [
        "compressed_avi_file_size", "unclassified",
    ]


def test_report_fields_are_preserved_and_group_counts_are_diagnostic_only():
    export_ids = ["44_ome_tiff_hyperstack_roundtrip", "58_hyperstack_multichannel_zproj_ome"]
    raw = {
        "n": 240, "classification_counts": {"MATCH_EXACT": 110, "OTHER_ERROR": 16},
        "canaries": [{"name": "select_window", "metrics": {}, "pass": True}],
        "denominators": {"arbitrable": 181},
        "rows": [
            {"id": case_id, "classification": "OTHER_ERROR", "n_shared_metrics": 0,
             "ij1_error_message": "File not found: missing.ome.tif",
             "ij1_error_reasons": ["stdout: java.lang.NullPointerException"],
             "py_metrics": {"ome_exists": "1"}, "ij1_metrics": {}}
            for case_id in export_ids
        ] + [{"id": "passing", "classification": "MATCH_EXACT", "n_shared_metrics": 1,
              "py_metrics": {"unit": "µm"}, "ij1_metrics": {"unit": "µm"}}],
    }
    before = deepcopy(raw)
    result = analyze_raw_report(raw)
    diagnostics = result.pop("diagnostics")
    assert raw == result == before
    assert [case["id"] for case in diagnostics["cases"]] == export_ids
    assert diagnostics["summary"]["OTHER_ERROR"] == {
        "count": 2, "groups": {"bioformats_export_dialog": {"count": 2, "case_ids": export_ids}},
    }
    assert diagnostics["summary"]["DIVERGENCE_BUG"] == {"count": 0, "groups": {}}
    result["denominators"]["arbitrable"] = 0
    result["rows"][0]["py_metrics"]["ome_exists"] = "0"
    diagnostics["cases"][0]["evidence"]["ij1_error_reasons"].clear()
    assert raw == before
    assert result["rows"][0]["ij1_error_reasons"] == before["rows"][0]["ij1_error_reasons"]


def test_cli_summary_and_annotated_json(tmp_path, capsys):
    raw = {"n": 1, "classification_counts": {"OTHER_ERROR": 1}, "rows": [
        {"id": "new_spec", "classification": "OTHER_ERROR", "ij1_err": "unknown error",
         "py_metrics": {"unit": "µm"}},
    ]}
    raw_path = tmp_path / "raw.json"
    out_path = tmp_path / "annotated.json"
    original = json.dumps(raw, ensure_ascii=False)
    raw_path.write_text(original, encoding="utf-8")
    assert main(["--raw", str(raw_path), "--json-out", str(out_path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "OTHER_ERROR: 1 cases", "  unclassified (1): new_spec", "DIVERGENCE_BUG: 0 cases",
    ]
    assert json.loads(out_path.read_text(encoding="utf-8")) == analyze_raw_report(raw)
    assert raw_path.read_text(encoding="utf-8") == original


def test_cli_rejects_writing_to_raw_path(tmp_path, capsys):
    path = tmp_path / "raw.json"
    path.write_text('{"rows": []}', encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        main(["--raw", str(path), "--json-out", str(path)])
    assert error.value.code == 2
    assert "different path" in capsys.readouterr().err
    assert path.read_text(encoding="utf-8") == '{"rows": []}'


@pytest.mark.parametrize("raw", [[], {}, {"rows": {}}, {"rows": [None]},
                                 {"rows": [], "diagnostics": {}}])
def test_invalid_raw_input_is_rejected(raw):
    with pytest.raises(ValueError, match="expected"):
        analyze_raw_report(raw)
