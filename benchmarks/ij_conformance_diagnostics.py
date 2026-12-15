"""Annotate saved IJ1 conformance reports using only their data and recorded evidence.

Run with `--raw REPORT` for a grouped summary, or add `--json-out PATH` to
save the original report fields alongside the per-case diagnostics.
"""
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path

_CLASSIFICATIONS = ("OTHER_ERROR", "DIVERGENCE_BUG")
_RAW = "raw report"
_DIALOGS = "Wave 8.3 (w8/dialogs.md)"
_FORMATS = "Wave 8.4 (w8/formats.md)"
_OBSERVABILITY = "Wave 8.5 (w8/observability.md)"
_CORPUS = "raw report and benchmarks/macro_corpus.py"
_IJ1_ERROR_FIELDS = (
    "ij1_err", "ij1_error_message", "ij1_interp_error_message",
    "ij1_error_reasons", "ij1_stderr_head",
)
_METRIC_FIELDS = ("diff_detail", "py_only_metrics", "ij1_only_metrics")


@dataclass(frozen=True)
class _Finding:
    bucket: str
    source: str
    explanation: str


@dataclass(frozen=True)
class _ErrorRule:
    finding: _Finding
    required: tuple[str, ...]
    related: tuple[str, ...] = ()
    # Tokens that must appear in the casefolded ij1_stderr_head, not just in other error fields.
    stderr: tuple[str, ...] = ()


@dataclass(frozen=True)
class _ComparisonRule:
    finding: _Finding
    metrics: frozenset[str]


_EXPORTER = _ErrorRule(
    _Finding("bioformats_export_dialog", _OBSERVABILITY,
             "The Bio-Formats exporter dereferences a null checkbox list at Exporter.java:332. "
             "The raw missing OME-TIFF file is a downstream symptom."),
    ("file not found:", ".ome.tif", "nullpointerexception"),
    ("macro canceled",),
)
_NONBLOCKING_EXPLANATION = (
    "The raw report's Exception Details: marker does not give the exception type. "
    "External Wave 8.3 probes found a VerifyError during NonBlockingGenericDialog "
    "construction at Functions.java:4011, before showDialog."
)
# Full case IDs and matching raw signatures link historical findings to the report.
# Broad messages such as NullPointerException alone cannot identify a cause across cases.
_ERROR_RULES = {
    "44_ome_tiff_hyperstack_roundtrip": _EXPORTER,
    "48_auto_threshold_batch_comparison": _ErrorRule(
        _Finding("threshold_option_fallback", "Wave 5 (w5/threshold.md:3-7)",
                 "The plugin offers MinError(I). The macro's MinError selects the Try all "
                 "fallback, which runs Intermodes and leaves a montage active. The driver "
                 "promotes the Intermodes warning to IJ1_ERROR even though the macro finishes."),
        ("intermodes threshold not found",),
    ),
    "58_hyperstack_multichannel_zproj_ome": _EXPORTER,
    "62_nonblocking_dialog_cell_gating": (
        _ErrorRule(
            _Finding("nonblocking_dialog_verifier", _DIALOGS, _NONBLOCKING_EXPLANATION
                     + " Table.setSelection still required a TextWindow after the dialog control."),
            ("exception details:",),
        ),
        _ErrorRule(
            _Finding("table_selection_text_window", _DIALOGS,
                     "Table.setSelection requires a TextWindow for GatedCells "
                     "(Functions.java:7335-7352). The headless table has no window."),
            ('"gatedcells" table not found',),
            stderr=("setselection",),
        ),
    ),
    "70_zstack_units_profile_table_clip": _ErrorRule(
        _Finding("results_window_guard", _OBSERVABILITY,
                 "String.copyResults hits the Results-window guard at Functions.java:5077-5083 "
                 "despite six table rows. Table selection separately requires a TextWindow."),
        ("functions.copyresults(", "no results"),
        ("macro canceled",),
    ),
    "78_hyperstack_calibration_units_batch": _EXPORTER,
    "79_string_format_checksum_ij_utils": _ErrorRule(
        _Finding("nonblocking_dialog_verifier", _DIALOGS, _NONBLOCKING_EXPLANATION),
        ("exception details:",),
    ),
    "88_print_to_window_commands_report": _ErrorRule(
        _Finding("report_text_window", _OBSERVABILITY,
                 "Functions.printToWindow cannot resolve the report TextWindow in headless IJ1 "
                 "(Functions.java:3699)."),
        ("functions.printtowindow(", "window not found"),
        ("macro canceled",),
    ),
    "123_histogram_stack_rgb_and_table": _ErrorRule(
        _Finding("histogram_dialog", _OBSERVABILITY,
                 "The histogram dialog throws a NullPointerException at Histogram.java:131, "
                 "leaving no histogram window for the table command. The audit found agreement "
                 "on all six underlying histogram data metrics."),
        ("no histogram window", "nullpointerexception"),
        ("macro canceled",),
    ),
    "134_macro_call_and_exec_external": _ErrorRule(
        _Finding("toolbar_unavailable", _OBSERVABILITY,
                 "A null Toolbar triggers the NullPointerException at IJ.java:1694 "
                 "before the macro reaches exec()."),
        ("nullpointerexception", "ij.settool(ij.java:1694)"),
    ),
    "142_rgb48_compressed_tiff_multipage": _ErrorRule(
        _Finding("compressed_rgb48_page_positioning", _FORMATS,
                 "The audit verified valid compressed strips and found IJ1 mispositioning "
                 "later RGB48 pages in Opener/ImageReader. The 16-bit control passed."),
        ("dataformatexception", "incorrect header check"),
    ),
    "145_channel_arranger_reorder_ratio": _ErrorRule(
        _Finding("channel_arranger_dialog", _DIALOGS,
                 "ChannelArranger.java:45 dereferences the headless dialog's null string-field "
                 "list before reordering. The static reorder agreed on all 3,456 pixels in "
                 "the control, while the original macro measured the unreordered channels."),
        ("nullpointerexception",),
    ),
    "154_avi_reader_writer_mjpg_yuv_codecs": _ErrorRule(
        _Finding("avi_reader_dialog", _FORMATS,
                 "YUY2 and MJPG both decode in the controls. The headless AVI Reader fails "
                 "at AVI_Reader.java:525, leaving no open image for the macro."),
        ("there are no images open", "nullpointerexception"),
        ("macro canceled",),
    ),
    "157_folder_opener_mixed_depth_stack": _ErrorRule(
        _Finding("folder_opener_directory_field", _DIALOGS,
                 "The headless FolderOpener dialog omits the Dir string, exhausting the "
                 "string fields at FolderOpener.java:618. Registering Dir restored all five "
                 "metrics on the original macro."),
        ("indexoutofboundsexception: index: 2, size: 2", "there are no images open"),
        ("macro canceled",),
    ),
    "162_include_helper_library_macro_runner": _ErrorRule(
        _Finding("macro_include_semantics", _FORMATS,
                 "IJ1 processes one literal leading #include and preserves the delimiters "
                 "(Editor.java:523-547). Fijera resolves nested local includes. The Batch 2 "
                 "baseline also shows a later index error reading the returned argument parts."),
        ("include file not found:", "bundle_162.ijm"),
        ("macro canceled", "index (1) out of 0-0 range"),
    ),
    "165_multiband_awt_channel_split_normalize": _ErrorRule(
        _Finding("fijera_registered_mb4_reader", _FORMATS,
                 "The custom .mb4 reader is registered only in Fijera. Java ImageIO recognized "
                 "neither the suffix nor the stream in the audit."),
        ("unsupported format or file not found:", ".mb4"),
        ("macro canceled",),
    ),
}

_VERSION_CHECK = _Finding(
    "runtime_version_check", _DIALOGS,
    "The ver_ok metric checks for the literal version 0.5.0. "
    "The Wave 8.3 control reports IJ1 1.54p99 after dialog construction succeeds.",
)
_COMPARISONS = {
    "74_show_info_overlay_selectable_threads": _ComparisonRule(
        _Finding("overlay_text_window_observability", _OBSERVABILITY,
                 "The overlay descriptions agreed in the audit. All four differing metrics "
                 "probe non-image windows, for which headless IJ1 creates no TextWindow."),
        frozenset({"info1_open", "info2_open", "threads_open", "win_cnt"}),
    ),
    "76_avi_hyperstack_overlay_export": _ComparisonRule(
        _Finding("compressed_avi_file_size", _CORPUS,
                 "png_bytes measures encoded PNG-in-AVI file length. That length depends on "
                 "the encoded representation. The raw AVI length and the sampled reopened "
                 "raw AVI metrics agree in the baseline."),
        frozenset({"png_bytes"}),
    ),
    "79_string_format_checksum_ij_utils": _ComparisonRule(_VERSION_CHECK, frozenset({"ver_ok"})),
    "141_exif_orientation_jpeg_pipeline": _ComparisonRule(
        _Finding("exif_reader_availability", _FORMATS,
                 "Exif_Reader is absent from the measured headless classpaths. IJ1 leaves "
                 "orientations 3, 6 and 8 uncorrected while Fijera applies the EXIF transforms."),
        frozenset({"h6", "h8", "tl3_g", "tl6_b", "tl8_g", "w6", "w8"}),
    ),
    "150_concatenator_hyperstack_and_timestamp": _ComparisonRule(
        _Finding("timestamp_text_rasterization", _CORPUS,
                 "m1 and m2 measure pixels after antialiased SansSerif timestamps are drawn, "
                 "so the means depend on text rasterization. Channel, slice and frame counts "
                 "agree in the baseline."),
        frozenset({"m1", "m2"}),
    ),
    "167_introspection_is_builtins_and_getinfo": _ComparisonRule(
        _Finding("environment_introspection", _OBSERVABILITY,
                 "The three differences observe the environment: Caps Lock is injected true "
                 "in Fijera and falls back to false in IJ1, and the window title and log checks "
                 "depend on window and log state. Eight other metrics agree in the baseline."),
        frozenset({"caps", "log_ok", "win_title"}),
    ),
}


def _strings(value: object) -> list[str]:
    values = value if isinstance(value, list) else [value]
    return [item for item in values if isinstance(item, str) and item.strip()]


def _error_findings(row: dict) -> list[_Finding]:
    stderr = [
        line.casefold() for line in _strings(row.get("ij1_stderr_head"))
    ] if row["classification"] == "OTHER_ERROR" else []
    errors = [
        line.casefold()
        for field in _IJ1_ERROR_FIELDS if field != "ij1_stderr_head"
        for line in _strings(row.get(field))
    ]
    errors.extend(stderr)
    findings = []
    rules = _ERROR_RULES.get(row.get("id"), ())
    if isinstance(rules, _ErrorRule):
        rules = (rules,)
    for rule in rules:
        if not all(any(token in line for line in errors) for token in rule.required):
            continue
        if not all(any(token in line for line in stderr) for token in rule.stderr):
            continue
        findings.append(rule.finding)
        recognized = rule.required + rule.related + rule.stderr
        errors = [line for line in errors if not any(token in line for token in recognized)]
    if errors or row.get("ij1_rc") not in (None, 0):
        findings.append(_Finding("unclassified", _RAW,
                                 "IJ1 reported error evidence outside the known signatures."))
    elif not findings and row.get("ij1_interp_was_error") is True:
        findings.append(_Finding("unclassified", _RAW,
                                 "IJ1 reported an interpreter error without a known signature."))
    if _strings(row.get("pyfiji_errors")):
        findings.append(_Finding("pyfiji_error", _RAW, "The raw report records PyFiji-side errors."))
    return findings


def _comparison_findings(row: dict) -> list[_Finding]:
    details = _strings(row.get("diff_detail"))
    keys = {detail.split(": ", 1)[0] for detail in details}
    rule = _COMPARISONS.get(row.get("id"))
    findings = []
    if rule and rule.metrics <= keys:
        findings.append(rule.finding)
        keys -= rule.metrics
    # The producer can truncate diff_detail and can report mismatched metric keys.
    n_diff = row.get("n_diff_abs")
    if (keys or any(_strings(row.get(field)) for field in ("py_only_metrics", "ij1_only_metrics"))
            or (isinstance(n_diff, int) and n_diff > len(details) and findings)):
        findings.append(_Finding("unclassified", _RAW,
                                 "Some metric differences have no known explanation in this reader."))
    return findings


def _case(row: dict) -> dict:
    findings = _error_findings(row)
    if row["classification"] == "DIVERGENCE_BUG":
        findings.extend(_comparison_findings(row))
    elif (row.get("id") == "79_string_format_checksum_ij_utils"
          and any(line.startswith("ver_ok: ") for line in _strings(row.get("diff_detail")))):
        findings.append(_VERSION_CHECK)
    if not findings:
        findings.append(_Finding("missing_evidence", _RAW,
                                 "The report does not contain enough evidence to assign a cause."))
    # Summaries count unique cases per bucket even when a case has several findings.
    buckets = {finding.bucket for finding in findings}
    status = "mixed" if len(buckets) > 1 else findings[0].bucket
    evidence = {
        field: row[field]
        for field in (*_IJ1_ERROR_FIELDS, "pyfiji_errors", *_METRIC_FIELDS)
        if _strings(row.get(field))
    }
    for field in ("ij1_rc", "ij1_interp_was_error", "n_shared_metrics", "n_diff_abs", "n_diff_rel"):
        if row.get(field) is not None:
            evidence[field] = row[field]
    return {
        "id": row.get("id"),
        "classification": row["classification"],
        "status": status,
        "evidence": deepcopy(evidence),
        "findings": [asdict(finding) for finding in findings],
    }


def analyze_raw_report(raw_dict: dict) -> dict:
    """Return an independent copy with additive diagnostics for errors and divergences.

    `diagnostics.cases` follows raw row order. `diagnostics.summary` groups cases
    by original classification and findings by diagnostic bucket. Each case
    counts once in its classification and can appear in multiple buckets.
    """
    if not isinstance(raw_dict, dict) or not isinstance(raw_dict.get("rows"), list):
        raise ValueError("expected a raw conformance report with a rows list")
    if "diagnostics" in raw_dict:
        raise ValueError("expected a raw report without a diagnostics field")
    if any(not isinstance(row, dict) for row in raw_dict["rows"]):
        raise ValueError("expected each raw report row to be an object")
    report = deepcopy(raw_dict)
    cases = []
    summary = {classification: {"count": 0, "groups": {}} for classification in _CLASSIFICATIONS}
    for row in report["rows"]:
        classification = row.get("classification")
        if classification not in _CLASSIFICATIONS:
            continue
        case = _case(row)
        cases.append(case)
        group_summary = summary[classification]
        group_summary["count"] += 1
        groups = group_summary["groups"]
        for bucket in dict.fromkeys(finding["bucket"] for finding in case["findings"]):
            ids = groups.setdefault(bucket, {"count": 0, "case_ids": []})
            ids["count"] += 1
            ids["case_ids"].append(case["id"])
    report["diagnostics"] = {"cases": cases, "summary": summary}
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--raw", type=Path, required=True, help="existing raw conformance JSON")
    parser.add_argument("--json-out", type=Path, help="write the annotated report as JSON")
    args = parser.parse_args(argv)
    try:
        report = analyze_raw_report(json.loads(args.raw.read_text(encoding="utf-8")))
        if args.json_out is not None:
            if args.json_out.resolve() == args.raw.resolve() or (
                args.json_out.exists() and args.json_out.samefile(args.raw)
            ):
                raise ValueError("--json-out must use a different path from --raw")
            with args.json_out.open("w", encoding="utf-8", newline="\n") as output:
                json.dump(report, output, ensure_ascii=False, indent=2)
                output.write("\n")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    for classification, summary in report["diagnostics"]["summary"].items():
        print(f"{classification}: {summary['count']} cases")
        for bucket, group in summary["groups"].items():
            ids = ", ".join(str(case_id) for case_id in group["case_ids"])
            print(f"  {bucket} ({group['count']}): {ids}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
