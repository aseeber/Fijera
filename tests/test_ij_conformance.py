"""`benchmarks/ij_conformance.py`: the versioned headless ImageJ 1.54p conformance runner.

Offline except the one `fiji_live` test: no JVM, no network (`urllib` is replaced), and
nothing is written outside `tmp_path`. Fijera-side outcomes on the canary macros are not
pinned here on purpose -- missing-`open` and unknown-`run` errors are being reworked.
"""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import zipfile

import pytest

from pyfiji.bench_core import (
    OUTCOME_KINDS,
    PIN_FIELDS,
    MacroRunResult,
    MacroSpec,
    validate_result_report,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "benchmarks" / "ij_conformance.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ij-conformance.yml"


def _load_runner():
    """Load the runner without leaving a bytecode cache in `benchmarks/`.

    The runner sets `sys.dont_write_bytecode` itself (it is a CLI); a test must not leave
    that flag flipped for the rest of the session, so it is restored here.
    """
    prior = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("ij_conformance_under_test", RUNNER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = prior
    return mod


ijc = _load_runner()


# ----------------------------------------------------------------------------- fixtures

def _spec(ijm: str = 'print("METRIC a=1");', sid: str = "t_spec") -> MacroSpec:
    return MacroSpec(id=sid, category="test", title="a test spec", setup=lambda wd: None,
                     ijm=ijm, check=lambda r: (True, ""))


def _metric_lines(metrics):
    return [f"METRIC {k}={v}" for k, v in metrics.items()]


def _py(metrics: dict, errors: list | None = None) -> MacroRunResult:
    return MacroRunResult(macro_id="t_spec", category="test", title="a test spec", passed=True,
                          detail="", wall_ms=1.5, peak_kb=None, metrics=dict(metrics), logs=_metric_lines(metrics),
                          errors=list(errors or []))


_PATCH = "===PATCH preinit-ok hgd=null-label-skip-ok==="
_DIAG = {"thread": "Run$_Macro$", "exception": "", "ij_error_message": None, "ij_log": None,
         "interp_was_error": False, "interp_error_message": None}
_END = "===JOB_END MS=12.5 ERR===="


def _driver_output(body="METRIC a=1", *, patch=_PATCH, diag=None, end=_END):
    if diag is None:
        diag = f"===JOB_DIAG {json.dumps(_DIAG)}==="
    return "\n".join((patch, body, diag, end))


def _ij(metrics: dict, err: str = "", stderr: str = "", reasons: list | None = None) -> dict:
    return {"rc": 0, "patch": "preinit-ok hgd=null-label-skip-ok", "ms": 10.0, "err": err,
            "stdout_lines": _metric_lines(metrics), "stderr": stderr, "metrics": dict(metrics),
            "error_reasons": list(reasons or []), "diag": dict(_DIAG)}


def _clean_driver_result(**over) -> dict:
    r = _ij({"a": "1"})
    r.update(over)
    return r


# ----------------------------------------------------------------------------- static scan

def test_scan_corpus_finds_exactly_the_59_fijera_extension_specs():
    scan = ijc.scan_corpus()
    assert scan["n"] == 240
    assert scan["n_fijera_ext"] == 59
    assert len(scan["fijera_ext_ids"]) == 59
    assert scan["arbitrable_ceiling"] == 181
    assert any(i.startswith("186_") for i in scan["fijera_ext_ids"])
    assert not any(i.startswith("162_") for i in scan["fijera_ext_ids"])
    # Offline: with no command census the pure-IJ1 counts are unknown, not zero.
    assert scan["pure_ij1_core"] is None


def test_scan_corpus_pure_ij1_needs_every_command_and_no_python_escape():
    specs = [_spec('run("Measure");', "a"), _spec('run("Nope");', "b"),
             _spec('runMacro("x.py"); run("Measure");', "c")]
    scan = ijc.scan_corpus(specs, core_cmds={"Measure"}, fiji_cmds={"Measure", "Nope"})
    rows = {r["id"]: r for r in scan["rows"]}
    assert [rows[i]["pure_ij1_core"] for i in "abc"] == [True, False, False]
    assert [rows[i]["pure_ij1_fiji"] for i in "abc"] == [True, True, False]
    assert scan["pure_ij1_core"] == 1 and scan["n_fijera_ext"] == 1


def test_core_subset_ids_all_exist_in_the_corpus():
    ids = {s.id for s in ijc.load_specs()}
    assert set(ijc.CORE_SUBSET) <= ids
    assert len(ijc.CORE_SUBSET) == 10
    assert not any(ijc.is_fijera_ext(s.ijm) for s in ijc.load_specs() if s.id in ijc.CORE_SUBSET)


# ----------------------------------------------------------------------------- shim jar

def test_make_shim_folds_the_manifest_and_writes_only_to_the_callers_path(tmp_path):
    jars = [tmp_path / "deep" / ("a_very_long_directory_name_" * 3) / f"lib{i}.jar" for i in range(6)]
    out = tmp_path / "shim.jar"
    before = set(RUNNER.parent.iterdir())
    assert ijc.make_shim(jars, out) == out
    assert set(RUNNER.parent.iterdir()) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["shim.jar"]
    with zipfile.ZipFile(out) as z:
        assert z.namelist() == ["META-INF/MANIFEST.MF"]
        raw = z.read("META-INF/MANIFEST.MF")
    lines = raw.split(b"\r\n")
    assert all(len(line) <= 72 for line in lines), [len(line) for line in lines]
    assert sum(1 for line in lines if line.startswith(b" ")) > 3
    # Unfolding (drop CRLF + one leading space) restores every URL intact.
    unfolded = raw.replace(b"\r\n ", b"").decode("utf-8")
    for j in jars:
        assert j.resolve().as_uri() in unfolded
    assert unfolded.startswith("Manifest-Version: 1.0\r\nClass-Path: file:")


def test_fold_manifest_short_value_is_one_line():
    assert ijc._fold_manifest("Class-Path", "file:/x.jar") == b"Class-Path: file:/x.jar\r\n"


# ----------------------------------------------------------------------------- error evidence

def test_ij1_error_reasons_is_empty_on_a_clean_run():
    assert ijc.ij1_error_reasons(_clean_driver_result()) == []


@pytest.mark.parametrize("over, needle", [
    ({"ij_error_message": "No window with the title"}, "IJ.getErrorMessage()"),
    ({"interp_was_error": True, "interp_error_message": "boom"}, "Interpreter.wasError()"),
    ({"diag": {"exception": "java.lang.NullPointerException"}}, "exception="),
    ({"patch": "preinit-ok hgd=FAILED x"}, "patch="),
    ({"diag": {}}, "no ===JOB_DIAG=== marker"),
    ({"stdout_lines": ['Unrecognized command: "No Such Command"']}, "stdout:"),
    ({"stdout_lines": ["\tat ij.Macro.trimKey(Macro.java:160)"]}, "stdout:"),
    ({"ij_log": "Macro Error: x in line 1"}, "log:"),
    ({"stderr": "Exception in thread main"}, "stderr:"),
])
def test_ij1_error_reasons_reports_each_kind_of_evidence(over, needle):
    reasons = ijc.ij1_error_reasons(_clean_driver_result(**over))
    assert any(needle in r for r in reasons), reasons


def test_benign_lines_are_not_errors():
    r = _clean_driver_result(stdout_lines=["NOTICE: Please restart ImageJ", "===MENUS builtins=5 err===",
                                           "METRIC note=File not found", ""])
    assert ijc.ij1_error_reasons(r) == []


def test_parse_driver_output_turns_error_evidence_into_err():
    out = _driver_output("Macro Error: nope\nMETRIC ok=1")
    r = ijc.parse_driver_output(out, "", 0)
    assert r["ms"] == 12.5 and r["patch"].startswith("preinit-ok")
    assert r["metrics"] == {"ok": "1"}
    assert r["err"].startswith("IJ1_ERROR: ")
    clean = ijc.parse_driver_output(out.replace("Macro Error: nope\n", ""), "", 0)
    assert clean["err"] == "" and clean["error_reasons"] == []


def test_results_table_beep_does_not_hide_metrics_or_diagnostics():
    out = _driver_output("\x07METRIC a=1", diag=f"\x07===JOB_DIAG {json.dumps(_DIAG)}===")
    result = ijc.parse_driver_output(out, "", 0)
    assert result["metrics"] == {"a": "1"} and not result["err"]


@pytest.mark.parametrize("out", [
    _driver_output(patch=""),
    _driver_output(patch="===PATCH preinit-ok hgd===="),
    _driver_output(patch="===PATCH preinit-ok hgd=FAILED x==="),
    _driver_output(patch="===PATCH preinit-ok hgd=ok,image-choice-FAILED-callback-not-run tables=ok==="),
    _driver_output(patch="===PATCH preinit-ok hgd=dir-field-ok,nonblocking-FAILED-callback-not-run==="),
    _driver_output(patch="===PATCH preinit-ok hgd=FAILED addDirectoryField,nonblocking-ok==="),
    _driver_output(patch="===PATCH preinit-ok hgd=ok tables=FAILED-callback-not-run rw=ok==="),
    _driver_output(patch="===PATCH preinit-ok hgd=ok tables=ok rw=FAILED-already-loaded==="),
    _driver_output(patch="===PATCH unpatched hgd=off==="),
    _driver_output(patch=_PATCH + "\n" + _PATCH),
    _driver_output(diag=""),
    _driver_output(diag="===JOB_DIAG {broken}==="),
    _driver_output(diag="===JOB_DIAG []==="),
    _driver_output(diag='===JOB_DIAG {"thread": "Run$_Macro$"}==='),
    _driver_output().replace('"ij_log": null', '"ij_log": 123'),
    _driver_output().replace('"ij_log": null', '"ij_log": "DIAG-FAILED boom"'),
    _driver_output(end=""),
    _driver_output(end="===JOB_END MS=1.2.3 ERR===="),
    _driver_output(end=_END + "\n" + _END),
    _driver_output(body=_END + "\nMETRIC a=1", end=""),
])
def test_invalid_driver_output_cannot_match_even_with_equal_metrics(out):
    r = ijc.parse_driver_output(out, "", 0)
    assert r["err"] and r["error_reasons"]
    assert ijc.compare(_spec(), _py({"a": "1"}), r)["classification"] == "OTHER_ERROR"


def test_command_dump_stops_after_patch_and_command_listing():
    out = _PATCH + "\n===CMD Measure\n===CMDCOUNT 1\n"
    r = ijc.parse_driver_output(out, "", 0, dump_commands=True)
    assert not r["err"] and not r["error_reasons"]
    assert r["stdout_lines"] == ["===CMD Measure", "===CMDCOUNT 1"]
    assert ijc.parse_driver_output(out.replace("preinit-ok", "FAILED"), "", 0, dump_commands=True)["err"]


# ----------------------------------------------------------------------------- classification

@pytest.mark.parametrize("ijm, py_m, ij_r, expected", [
    ('print("METRIC a=1");', {"a": "1"}, _ij({"a": "1.0004"}), "MATCH_EXACT"),
    ('print("METRIC a=1");', {"a": "1"}, _ij({"a": "1.005"}), "MATCH_CLOSE"),
    ('print("METRIC a=1");', {"a": "1"}, _ij({"a": "2"}), "DIVERGENCE_BUG"),
    ('print("METRIC a=1");', {"a": "x"}, _ij({"a": "y"}), "DIVERGENCE_BUG"),
    ('print("METRIC a=1");', {"a": "1"},
     _ij({}, err="IJ1_ERROR", reasons=["java.awt.HeadlessException"]), "HEADLESS_STILL_BLOCKED"),
    ('print("METRIC a=1");', {"a": "1"},
     _ij({}, err='IJ1_ERROR: Unrecognized command: "Foo"'), "LAYER_B_OR_FIJI_EXT"),
    ('print("METRIC a=1");', {"a": "1"},
     {**_ij({}, err="IJ1_ERROR: stdout: java.lang.NullPointerException"),
      "stdout_lines": ["java.lang.NullPointerException", "\tat loci.plugins.out.Exporter.run(Exporter.java:332)"]},
     "LAYER_B_OR_FIJI_EXT"),
    ('print("METRIC a=1");', {"a": "1"}, _ij({}, err="PROBE_TIMEOUT after 90000ms"), "OTHER_ERROR"),
    ('print("METRIC a=1");', {"a": "1"}, _ij({}), "DIVERGENCE_BUG"),
    ('print("METRIC a=1");', {"a": "1"}, _ij({"b": "1"}), "DIVERGENCE_BUG"),
    ('runMacro("{WORKDIR}/x.py");', {"a": "1"}, _ij({"a": "1"}), "NOT_ARBITRABLE_FIJERA_EXT"),
    ('runMacro("{WORKDIR}/x.py");', {}, ijc.skipped_ij1_result("no JVM"), "NOT_ARBITRABLE_FIJERA_EXT"),
])
def test_compare_covers_all_seven_buckets(ijm, py_m, ij_r, expected):
    row = ijc.compare(_spec(ijm), _py(py_m), ij_r)
    assert row["classification"] == expected
    assert row["classification"] in ijc.CLASSIFICATIONS


def test_compare_bucket_population_is_exactly_seven():
    assert len(set(ijc.CLASSIFICATIONS)) == 7


@pytest.mark.parametrize("py_m, ij_m", [
    ({}, {}),
    ({}, {"a": "1"}),
    ({"a": "1", "b": "2"}, {"a": "1"}),
    ({"a": "1"}, {"a": "1", "b": "2"}),
    ({"a": "1"}, {"a": "1.005", "b": "2"}),
])
def test_key_sets_must_be_nonempty_and_equal(py_m, ij_m):
    row = ijc.compare(_spec(), _py(py_m), _ij(ij_m))
    assert row["classification"] == "DIVERGENCE_BUG"
    assert row["py_only_metrics"] == sorted(py_m.keys() - ij_m.keys())
    assert row["ij1_only_metrics"] == sorted(ij_m.keys() - py_m.keys())
    assert "metric keys" in row["diff_detail"][0]


@pytest.mark.parametrize("py, ij", [
    ("NaN", "NaN"), ("inf", "inf"), ("-inf", "-inf"), ("inf", "-inf"),
    ("1", "NaN"), ("NaN", "1"), ("1", "inf"), ("-inf", "1"),
])
def test_nonfinite_measurements_always_diverge(py, ij):
    row = ijc.compare(_spec(), _py({"a": py}), _ij({"a": ij}))
    assert row["classification"] == "DIVERGENCE_BUG"
    assert row["n_diff_abs"] == row["n_diff_rel"] == 1
    assert "nonfinite" in row["diff_detail"][0]


@pytest.mark.parametrize("side", ["PyFiji", "IJ1"])
@pytest.mark.parametrize("first, expected", [
    ("METRIC a=1", "MATCH_EXACT"),
    ("METRIC a=2", "DIVERGENCE_BUG"),
    ("METRIC a", "DIVERGENCE_BUG"),
])
def test_raw_metric_lines_checked_before_grading(side, first, expected):
    py = _py({"a": "1"})
    if side == "PyFiji":
        py.logs.insert(0, first)
    body = first + "\nMETRIC a=1" if side == "IJ1" else "METRIC a=1"
    ij = ijc.parse_driver_output(_driver_output(body), "", 0)
    assert py.metrics == ij["metrics"] == {"a": "1"}
    row = ijc.compare(_spec(), py, ij)
    assert row["classification"] == expected
    if expected == "DIVERGENCE_BUG":
        assert side in row["diff_detail"][0]


def _with_log(body: str, ij_log: str | None) -> dict:
    diag = f"===JOB_DIAG {json.dumps({**_DIAG, 'ij_log': ij_log})}==="
    return ijc.parse_driver_output(_driver_output(body, diag=diag), "", 0)


@pytest.mark.parametrize("ij_log, py_m, metrics, expected, valid", [
    # An identical repeat in the Log window is one measurement.
    ("METRIC a=1", {"a": "1"}, {"a": "1"}, "MATCH_EXACT", True),
    # A key only the Log window carries is a measurement, and enters the key comparison.
    ("METRIC b=2", {"a": "1", "b": "2"}, {"a": "1", "b": "2"}, "MATCH_EXACT", True),
    ("METRIC b=2", {"a": "1"}, {"a": "1", "b": "2"}, "DIVERGENCE_BUG", False),
    # stdout and the Log window disagree: no measurement, whatever PyFiji says.
    ("METRIC a=2", {"a": "1"}, {"a": "1"}, "DIVERGENCE_BUG", False),
    ("METRIC a=2", {"a": "2"}, {"a": "1"}, "DIVERGENCE_BUG", False),
    # A malformed METRIC line in the Log window fails as it would on stdout.
    ("METRIC a", {"a": "1"}, {"a": "1"}, "DIVERGENCE_BUG", False),
    ("METRIC b=2\nMETRIC b=3", {"a": "1", "b": "3"}, {"a": "1", "b": "3"}, "DIVERGENCE_BUG", False),
    (None, {"a": "1"}, {"a": "1"}, "MATCH_EXACT", True),
])
def test_ij_log_metrics_are_validated_and_merged_with_stdout(ij_log, py_m, metrics, expected, valid):
    ij = _with_log("METRIC a=1", ij_log)
    assert not ij["err"] and ij["metrics"] == metrics
    assert bool(ij["metric_issues"]) == (ij_log in ("METRIC a=2", "METRIC a", "METRIC b=2\nMETRIC b=3"))
    row = ijc.compare(_spec(), _py(py_m), ij)
    assert row["classification"] == expected
    assert row["evidence_valid"] is valid
    assert bool(row["evidence_issues"]) is not valid
    if ij_log == "METRIC a=2":
        assert any("stdout vs log conflict" in i for i in row["evidence_issues"])
        assert any("stdout vs log conflict" in d for d in row["diff_detail"])


@pytest.mark.parametrize("out, where", [
    ("METRIC a=1\n" + _driver_output(), "before ===PATCH==="),
    ("\x07METRIC a=1\n" + _driver_output(), "before ===PATCH==="),
    (_driver_output(diag=f"===JOB_DIAG {json.dumps(_DIAG)}===\nMETRIC b=2"), "after ===JOB_DIAG==="),
    (_driver_output() + "\nMETRIC b=2", "after ===JOB_DIAG==="),
])
def test_metrics_outside_the_patch_to_diag_window_are_driver_errors(out, where):
    r = ijc.parse_driver_output(out, "", 0)
    assert any(e.startswith(f"METRIC {where}") for e in r["marker_errors"]), r["marker_errors"]
    assert r["err"] and r["metrics"] == {"a": "1"}
    # The raw stream keeps the stray line as evidence.
    assert sum(ln.startswith("METRIC") for ln in r["stdout_lines"]) == 2
    row = ijc.compare(_spec(), _py({"a": "1"}), r)
    assert row["classification"] == "OTHER_ERROR" and row["evidence_valid"] is False


@pytest.mark.parametrize("py_m, ij_m, expected, valid", [
    ({"a": "1"}, {"a": "1"}, "MATCH_EXACT", True),
    ({"a": "1"}, {"a": "1.005"}, "MATCH_CLOSE", True),
    ({"a": "1"}, {"a": "2"}, "DIVERGENCE_BUG", True),
    ({"a": "x"}, {"a": "y"}, "DIVERGENCE_BUG", True),
    ({"a": "1"}, {"a": ""}, "DIVERGENCE_BUG", True),  # an empty value is a value (Wave 11 row 167)
    ({}, {}, "DIVERGENCE_BUG", False),
    ({"a": "1"}, {}, "DIVERGENCE_BUG", False),
    ({"a": "1", "b": "2"}, {"a": "1"}, "DIVERGENCE_BUG", False),
    ({"a": "NaN"}, {"a": "NaN"}, "DIVERGENCE_BUG", False),
    ({"a": "1"}, {"a": "inf"}, "DIVERGENCE_BUG", False),
])
def test_only_complete_finite_measurements_are_evidence(py_m, ij_m, expected, valid):
    row = ijc.compare(_spec(), _py(py_m), _ij(ij_m))
    assert row["classification"] == expected
    assert row["evidence_valid"] is valid
    assert ijc.row_evidence(row) == (valid, row["evidence_issues"])


@pytest.mark.parametrize("ij_r", [
    _ij({}, err="PROBE_TIMEOUT after 90000ms"),
    _ij({}, err='IJ1_ERROR: Unrecognized command: "Foo"'),
    ijc.skipped_ij1_result("no JVM"),
])
def test_rows_without_a_clean_graded_run_are_not_evidence(ij_r):
    row = ijc.compare(_spec(), _py({"a": "1"}), ij_r)
    assert row["classification"] not in ijc.GRADED_KINDS
    assert row["evidence_valid"] is False
    assert row["evidence_issues"][0] == f"no comparable run: {row['classification']}"


def test_a_malformed_row_fails_but_leaves_the_disagreement_rate():
    rows = [
        ijc.compare(_spec(sid="m"), _py({"a": "1"}), _ij({"a": "1"})),
        ijc.compare(_spec(sid="d"), _py({"a": "1"}), _ij({"a": "2"})),
        ijc.compare(_spec(sid="x"), _py({"a": "1"}), _with_log("METRIC a=1", "METRIC a")),
    ]
    assert [r["classification"] for r in rows] == ["MATCH_EXACT", "DIVERGENCE_BUG", "DIVERGENCE_BUG"]
    report = ijc.build_contract_report(rows, release_date="2026-12-13", fijera_version="0.5.0")
    assert validate_result_report(report) == []
    assert report["engine_disagreement_rate"] == 0.5
    assert report["tiers"] == {
        "imagej-verified": {"n_rows": 2, "pass": 1, "pass_rate": 0.5},
        "fijera-trusted": {"n_rows": 1, "pass": 0, "pass_rate": 0.0},
    }
    assert report["evidence_validity"]["n_comparable"] == 2
    assert report["evidence_validity"]["n_graded_evidence_invalid"] == 1
    assert report["evidence_validity"]["n_rows_rederived"] == 0
    by_id = {r["template_id"]: r for r in report["results"]}
    assert [by_id[i]["evidence_valid"] for i in "mdx"] == [True, True, False]
    assert by_id["x"]["outcome"] == "wrong" and by_id["x"]["evidence_issues"]
    assert "Only the 2 of 3 rows" in report["self_judging_disclosure"]
    assert "among them 1 rows that fail" in report["self_judging_disclosure"]


@pytest.mark.parametrize("over, valid", [
    ({}, True),
    ({"ij1_metrics": {}}, False),
    ({"ij1_metrics": {"a": "1", "b": "2"}}, False),
    ({"ij1_metrics": {"a": "nan"}}, False),
    ({"ij1_stdout_lines": ["METRIC a=1"], "ij1_log": "METRIC a=1"}, True),
    ({"ij1_stdout_lines": ["METRIC a=1"], "ij1_log": None}, True),
    ({"ij1_stdout_lines": ["METRIC a=1"], "ij1_log": "METRIC a=2"}, False),
    ({"ij1_stdout_lines": ["METRIC a=1", "METRIC a"], "ij1_log": None}, False),
    ({"ij1_stdout_lines": [], "ij1_log": "METRIC a"}, False),
])
def test_historical_rows_are_rederived_conservatively(over, valid):
    row = {**_row("DIVERGENCE_BUG", "h"), **over}
    assert "evidence_valid" not in row
    ok, issues = ijc.row_evidence(row)
    assert ok is valid and bool(issues) is not valid
    report = ijc.build_contract_report([_row("MATCH_EXACT", "m"), row], release_date="2026-12-13",
                                       fijera_version="0.5.0")
    assert report["evidence_validity"]["n_rows_rederived"] == 2
    assert report["engine_disagreement_rate"] == (0.5 if valid else 0.0)
    assert report["tiers"]["imagej-verified"]["n_rows"] == (2 if valid else 1)


def test_an_explicit_evidence_verdict_is_not_second_guessed():
    row = {**_row("MATCH_EXACT", "m"), "evidence_valid": False, "evidence_issues": ["x"]}
    assert ijc.row_evidence(row) == (False, ["x"])
    report = ijc.build_contract_report([row], release_date="2026-12-13", fijera_version="0.5.0")
    assert report["tiers"]["imagej-verified"] == {"n_rows": 0, "pass": 0, "pass_rate": 0.0}
    assert report["tiers_summary"]["imagej_verified"]["n"] == 0


@pytest.mark.parametrize("ij_m", [{"a": "1"}, {"a": "1.005"}, {"a": "9"}])
def test_a_pyfiji_side_error_overrides_any_match_or_divergence(ij_m):
    row = ijc.compare(_spec(), _py({"a": "1"}, errors=["Macro Error: boom"]), _ij(ij_m))
    assert row["classification"] == "OTHER_ERROR"
    assert any("PyFiji side errored" in d for d in row["diff_detail"])


def test_tolerances_match_bench_core():
    assert ijc.ABS_TOL == 1e-3 == MacroSpec.__dataclass_fields__["compare_tol"].default
    assert ijc.REL_TOL == 0.01


def test_fijera_extension_specs_launch_no_jvm(monkeypatch):
    launched = []
    monkeypatch.setattr(ijc, "run_ij1", lambda s, engine: launched.append(s.id) or _ij({"a": "1"}))
    monkeypatch.setattr(ijc, "run_fijera", lambda s: _py({"a": "1"}))
    specs = [_spec(sid="plain"), _spec('runMacro("{WORKDIR}/x.py");', sid="ext")]
    rows = ijc.run_specs(specs, engine=None, workers=1)
    assert launched == ["plain"]
    assert [r["classification"] for r in rows] == ["MATCH_EXACT", "NOT_ARBITRABLE_FIJERA_EXT"]
    launched.clear()
    ijc.run_specs(specs, engine=None, workers=1, force_run_ext=True)
    assert sorted(launched) == ["ext", "plain"]


# ----------------------------------------------------------------------------- contract report

def _row(cls: str, sid: str, err: str = "") -> dict:
    return {"id": sid, "classification": cls, "py_metrics": {"a": "1"}, "ij1_metrics": {"a": "1"},
            "diff_detail": [], "ij1_err": err, "ij1_ms": 5.0, "pyfiji_ms": 2.0}


def test_build_contract_report_validates_and_summarises_the_tiers():
    rows = [_row("MATCH_EXACT", "a"), _row("MATCH_CLOSE", "b"), _row("DIVERGENCE_BUG", "c"),
            _row("NOT_ARBITRABLE_FIJERA_EXT", "d"), _row("LAYER_B_OR_FIJI_EXT", "e"),
            _row("HEADLESS_STILL_BLOCKED", "f"), _row("OTHER_ERROR", "g", "PROCESS_TIMEOUT"),
            _row("OTHER_ERROR", "h", "IJ1_ERROR: x")]
    specs = [_spec(sid=r["id"]) for r in rows]
    report = ijc.build_contract_report(rows, specs, release_date="2026-12-13", fijera_version="0.5.0")
    assert validate_result_report(report) == []
    for field in PIN_FIELDS:
        assert report[field]
    assert report["schema_version"] == "1.0"
    assert report["evidence_tier"] == "imagej-verified"
    assert report["reference_engine"] == "ij-1.54p+ij1-patcher-1.2.6"
    assert report["template_hash"] == ijc.template_hash(specs)
    by_id = {r["template_id"]: r for r in report["results"]}
    assert {i: by_id[i]["outcome"] for i in "abcdefgh"} == {
        "a": "pass", "b": "pass", "c": "wrong", "d": "blocked", "e": "blocked", "f": "blocked",
        "g": "error", "h": "error"}
    assert {i: by_id[i]["conformance_outcome"] for i in "dgh"} == {
        "d": "skipped", "g": "timeout", "h": "error"}
    assert all(r["outcome"] in OUTCOME_KINDS and r["seed"] == 0 for r in report["results"])
    assert report["tiers_summary"] == {
        "imagej_verified": {"n": 2, "pct": 25.0},
        "fijera_ext": {"n": 1, "pct": 12.5},
        "blocked_or_other": {"n": 5, "pct": 62.5},
    }
    assert report["classification_counts"] == {
        "MATCH_EXACT": 1, "MATCH_CLOSE": 1, "DIVERGENCE_BUG": 1, "HEADLESS_STILL_BLOCKED": 1,
        "LAYER_B_OR_FIJI_EXT": 1, "OTHER_ERROR": 2, "NOT_ARBITRABLE_FIJERA_EXT": 1}
    assert report["engine_disagreement_rate"] == round(1 / 3, 4)
    assert report["self_judging_disclosure"]


def test_template_hash_moves_with_the_ijm_source():
    assert ijc.template_hash([_spec("a")]) != ijc.template_hash([_spec("b")])
    assert ijc.template_hash([_spec(sid="x"), _spec(sid="y")]) == ijc.template_hash(
        [_spec(sid="y"), _spec(sid="x")])


def test_an_empty_report_still_validates():
    assert validate_result_report(ijc.build_contract_report([], release_date="2026-12-13")) == []


# ----------------------------------------------------------------------------- jars & environment

class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def _pin_fake_jars(monkeypatch, payloads: dict[str, bytes]) -> list[str]:
    pins = {name: (hashlib.sha256(data).hexdigest(), f"https://example.invalid/{name}")
            for name, data in payloads.items()}
    monkeypatch.setattr(ijc, "PINNED_JARS", pins)
    urls = []

    def fake_urlopen(url, timeout=None):
        urls.append(url)
        return _FakeResponse(payloads[url.rsplit("/", 1)[1]])

    monkeypatch.setattr(ijc.urllib.request, "urlopen", fake_urlopen)
    return urls


def test_pinned_jars_are_the_three_scijava_artifacts():
    assert sorted(ijc.PINNED_JARS) == ["ij-1.54p.jar", "ij1-patcher-1.2.6.jar", "javassist-3.30.2-GA.jar"]
    for name, (sha, url) in ijc.PINNED_JARS.items():
        assert len(sha) == 64 and int(sha, 16) >= 0
        assert url.startswith("https://maven.scijava.org/") and url.endswith("/" + name)


def test_fetch_jars_verifies_and_skips_what_is_already_there(tmp_path, monkeypatch):
    urls = _pin_fake_jars(monkeypatch, {"one.jar": b"first", "two.jar": b"second"})
    got = ijc.fetch_jars(tmp_path / "jars")
    assert [p.read_bytes() for p in got] == [b"first", b"second"]
    assert len(urls) == 2
    assert sorted(p.name for p in (tmp_path / "jars").iterdir()) == ["one.jar", "two.jar"]
    ijc.fetch_jars(tmp_path / "jars")
    assert len(urls) == 2, "a jar already matching its pin was downloaded again"


def test_fetch_jars_rejects_a_digest_mismatch_and_leaves_nothing(tmp_path, monkeypatch):
    _pin_fake_jars(monkeypatch, {"one.jar": b"first"})
    monkeypatch.setattr(ijc.urllib.request, "urlopen", lambda url, timeout=None: _FakeResponse(b"tampered"))
    with pytest.raises(ijc.ConformanceEnvError, match="sha256 mismatch"):
        ijc.fetch_jars(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_core_jars_refuses_a_jar_that_differs_from_its_pin(tmp_path, monkeypatch):
    _pin_fake_jars(monkeypatch, {"one.jar": b"first"})
    (tmp_path / "one.jar").write_bytes(b"other")
    with pytest.raises(ijc.ConformanceEnvError, match="differs from the pin"):
        ijc.core_jars(tmp_path)
    (tmp_path / "one.jar").write_bytes(b"first")
    assert ijc.core_jars(tmp_path) == [tmp_path / "one.jar"]


def test_resolve_jjs_flag_then_env(tmp_path, monkeypatch):
    flag, env = tmp_path / "flag_bin", tmp_path / "env_bin"
    flag.write_bytes(b"")
    env.write_bytes(b"")
    monkeypatch.setenv("IJ_CONFORMANCE_JJS", str(env))
    assert ijc.resolve_jjs(str(flag)) == flag
    assert ijc.resolve_jjs(None) == env
    with pytest.raises(ijc.ConformanceEnvError):
        ijc.resolve_jjs(str(tmp_path / "absent"))


def test_resolve_jars_dir_priority(tmp_path, monkeypatch):
    monkeypatch.setenv("IJ_CONFORMANCE_JARS_DIR", str(tmp_path / "env"))
    assert ijc.resolve_jars_dir(str(tmp_path / "flag")) == tmp_path / "flag"
    assert ijc.resolve_jars_dir(None, str(tmp_path / "fiji")) == tmp_path / "env"
    monkeypatch.delenv("IJ_CONFORMANCE_JARS_DIR")
    assert ijc.resolve_jars_dir(None, str(tmp_path / "fiji")) == tmp_path / "fiji" / "jars"


@pytest.mark.parametrize("fault", [
    None, "wrong_error", "failed_patch", "missing_patch", "missing_diag", "missing_end",
    "crash", "launch", "timeout", "exception", "continued", "continued_in_log",
])
def test_fatal_canaries_require_the_expected_macro_abort(monkeypatch, fault):
    messages = {
        "canary_select_window": 'No window with the title "no_such_window" found.',
        "canary_unknown_cmd": 'Unrecognized command: "No Such Command"',
        "canary_runmacro_py": "Cannot instantiate headless dialog except in macro mode",
    }

    def run(macro, wd, engine, name):
        if fault == "launch":
            raise OSError("could not start jjs")
        if name not in messages:
            return ijc.parse_driver_output(_driver_output(), "", 0)
        msg = messages[name]
        if fault == "wrong_error":
            msg = messages["canary_unknown_cmd" if name == "canary_select_window" else "canary_select_window"]
        diag = dict(_DIAG)
        end = _END
        if name == "canary_unknown_cmd":
            diag.update(interp_was_error=True, interp_error_message=msg)
        else:
            diag.update(ij_error_message=msg, exception="java.lang.RuntimeException: Macro canceled")
            end = _END.replace("ERR=", f"ERR={diag['exception']} :: ij.Macro.abort(Macro.java:76)")
        patch = _PATCH
        if fault == "failed_patch":
            patch = patch.replace("null-label-skip-ok", "FAILED")
        elif fault == "missing_patch":
            patch = ""
        elif fault == "missing_end":
            end = ""
        elif fault == "timeout":
            end = "===JOB_END MS=90000 ERR=PROBE_TIMEOUT after 90000ms==="
        elif fault == "exception":
            diag["exception"] = "java.lang.NullPointerException"
        elif fault == "continued_in_log":
            diag["ij_log"] = "METRIC ok=1"
        out = _driver_output("METRIC ok=1" if fault == "continued" else "", patch=patch, end=end,
                             diag="" if fault == "missing_diag" else f"===JOB_DIAG {json.dumps(diag)}===")
        return ijc.parse_driver_output(out, "", -9 if fault == "crash" else 0)

    monkeypatch.setattr(ijc, "run_ij1_source", run)
    rows, ok = ijc.run_canaries(engine=None)
    fatal = [r for r in rows if r["must_error"]]
    assert {r["name"] for r in fatal} == set(messages)
    assert ok is (fault is None)
    assert all(r["pass"] is ok for r in fatal)
    assert all(r["pass"] for r in rows if not r["must_error"])
    assert all(r["aborted_before_metric"] is (fault not in ("continued", "continued_in_log")) for r in fatal)


def test_the_driver_keeps_the_hardened_w3_1_semantics():
    js = ijc._DRIVER_JS
    assert '"Run$_Macro$"' in js
    assert "if (job.redirect_errors) IJ.redirectErrorMessages(true);" in js
    assert "===JOB_DIAG " in js
    assert "null-label-skip-ok" in js and "results-window-sync-ok" in js
    assert 'getDeclaredMethod("displayResults")' in js and 'getDeclaredMethod("show", sigS)' in js


def test_the_driver_restores_the_dialog_values_the_headless_dialog_drops():
    js = ijc._DRIVER_JS
    # One hgd block, one toClass: a class can be defined only once.
    assert js.count("hgd.toClass(loader") == 1
    assert "if (job.fix_hgd !== false || job.fix_hgd_text !== false) {" in js
    # Text areas (Convolve's text1=[...]): default on, keyed text1 then text2.
    assert "if (job.fix_hgd_text !== false) {" in js
    assert 'getDeclaredMethod("getNextText").setBody(' in js
    assert 'ij.Macro.getValue(o, \\"text1\\", text)' in js and 'ij.Macro.getValue(o, \\"text2\\", text)' in js
    assert "text-areas-ok" in js
    # The GenericDialog override must also run when table emulation is disabled.
    assert "if (job.fix_hgd_image !== false || patchTables) {" in js
    assert "if (job.fix_hgd_image !== false) {" in js
    assert 'patchImageChoices(getCt.invoke(hacker, "ij.gui.GenericDialog"))' in js
    assert "public void addImageChoice(" in js and "public ij.ImagePlus getNextImage()" in js
    assert "image-choice-FAILED-callback-not-run" in js and "image-choice-ok" in js


def test_option_driven_dialog_hooks_are_narrowly_guarded():
    js = ijc._DRIVER_JS
    guard = "if (java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null)"
    directory = js[js.index("if (job.fix_hgd_dir_field !== false) {"):js.index("hgd.toClass(loader")]
    assert 'getDeclaredMethod("addDirectoryField", dirSig).insertBefore(' in directory
    assert guard in directory
    assert "$2==null ? 25 : Math.min(60, Math.max(25, $2.length()))" in directory
    assert "addStringField($1, ij.IJ.addSeparator($2), columns)" in directory
    hook = js[js.index("if (job.fix_hgd_nonblocking !== false) {"):js.index("if (!patchTables) return null;")]
    assert 'getDeclaredMethod("doDialog").insertAt(4011,' in hook
    assert guard in hook and "if (line != 4011) throw" in hook
    assert "gd = ij.gui.GUI.newNonBlockingDialog(getStringArg()); return null;" in hook
    assert hook.count("getStringArg()") == 1


def test_report_keeps_the_complete_dialog_and_table_patch_marker():
    note = ("preinit-ok hgd=null-label-skip-ok,text-areas-ok,dir-field-ok,image-choice-ok,"
            "nonblocking-ok tables=functions-getRT-ok,lifecycle-ok rw=headless-tables-ok "
            "rw=results-window-sync-ok")
    result = ijc.parse_driver_output(_driver_output(patch=f"===PATCH {note}==="), "", 0)
    row = ijc.compare(_spec(), _py({"a": "1"}), result)
    assert row["classification"] == "MATCH_EXACT"
    assert row["ij1_patch"] == note


def test_the_driver_emulates_titled_tables_headless_by_default():
    js = ijc._DRIVER_JS
    # The table hooks keep both guards inside the shared preinit callback.
    assert "var patchTables = job.fix_results_window !== false && job.fix_headless_tables !== false;" in js
    assert "if (!patchTables) return null;" in js
    assert "if (job.fix_headless_tables !== false) {" in js
    assert "LegacyInjector.preinit(loader);" in js and "if (!preinitDone) {" in js
    # Functions.getRT is patched on the patcher's own CodeHacker, in an "after" callback,
    # because ij.macro.Functions is already defined once preinit returns.
    assert 'LegacyInjector.class.getDeclaredField("after")' in js
    assert '"net.imagej.patcher.LegacyInjector$Callback"' in js and "java.lang.reflect.Proxy.newProxyInstance" in js
    assert 'getCt.invoke(hacker, "ij.macro.Functions")' in js
    assert 'funcs.getDeclaredMethod("getRT", one).insertBefore(' in js
    assert 'funcs.getDeclaredMethod("getResultsTable", boolArg).insertBefore(' in js
    assert "ij.measure.ResultsTable.getResultsTable(name)" in js and "ij.measure.ResultsTable.getActiveTable()" in js
    for step in ("env.disableInitializer();", "env.noPluginClassLoader();",
                 "env.suppressIJ1ScriptDiscovery();", "env.applyPatches();"):
        assert step in js
    # Show and direct system-table replacements share the ordered title registry.
    assert "public static java.util.LinkedHashMap _headlessTables = new java.util.LinkedHashMap();" in js
    assert 'an.getDeclaredMethod("setResultsTable").insertBefore(' in js
    assert "_headlessTables.put(title, this); _headlessFront = this;" in js
    assert 'getDeclaredMethod("getResultsTable", sigS).insertAfter(' in js
    assert 'getDeclaredMethod("getActiveTable").insertAfter(' in js
    assert "tables=functions-getRT-ok" in js and "rw=headless-tables-ok" in js
    # An unrun callback is a reported failure, not a silent pass.
    assert '"tables=FAILED-callback-not-run"' in js


def test_batch_processor_patch_and_loci_fiji_ext_classification():
    js = ijc._DRIVER_JS
    assert "if (job.fix_batch_processor !== false) {" in js
    bp_section = js[js.index("if (job.fix_batch_processor !== false) {"):]
    assert "bp=FAILED-already-loaded" in bp_section
    assert "bp=batch-processor-ok" in bp_section
    assert "bp=FAILED " in bp_section
    assert "java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null" in bp_section
    for method_name in ("addPanels", "addButtons", "showDialog", "run", "runMacro"):
        assert f'"{method_name}"' in bp_section

    # Failed patch marker on bp= must still be flagged as a driver error.
    bad_bp = _driver_output(patch="===PATCH preinit-ok hgd=null-label-skip-ok bp=FAILED boom===")
    parsed = ijc.parse_driver_output(bad_bp, "", 0)
    assert parsed["error_reasons"]
    assert ijc.compare(_spec(), _py({"a": "1"}), parsed)["classification"] == "OTHER_ERROR"

    # loci.plugins. Bio-Formats frames classify as LAYER_B_OR_FIJI_EXT only on fiji_compatible=False specs.
    loci_ij = {
        **_ij({}, err="IJ1_ERROR: stdout: java.lang.NullPointerException"),
        "stdout_lines": [
            "NOTICE: Please restart ImageJ",
            "java.lang.NullPointerException",
            "\tat loci.plugins.out.Exporter.run(Exporter.java:332)",
        ],
    }
    compat_spec = MacroSpec(id="t_compat", category="test", title="compat",
                            setup=lambda wd: None, ijm='print("METRIC a=1");',
                            check=lambda r: (True, ""), fiji_compatible=True)
    assert ijc.compare(_spec(), _py({"a": "1"}), loci_ij)["classification"] == "LAYER_B_OR_FIJI_EXT"
    assert ijc.compare(compat_spec, _py({"a": "1"}), loci_ij)["classification"] == "OTHER_ERROR"


def test_run_jjs_is_headless_with_a_fake_home_and_tolerant_decoding(tmp_path, monkeypatch):
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"], seen["kw"] = cmd, kw
        # The JVM runs inside the job's temp dir, never the checkout.
        cwd = pathlib.Path(kw["cwd"])
        seen["cwd_exists"], seen["cwd_has_driver"] = cwd.is_dir(), (cwd / "driver.js").is_file()
        return subprocess.CompletedProcess(cmd, 0, "===JOB_DIAG {}===\n===JOB_END MS=1 ERR====\n", "")

    monkeypatch.setattr(ijc.subprocess, "run", fake_run)
    engine = ijc.Engine(tmp_path / "bin", tmp_path / "shim.jar", tmp_path / "home")
    ijc.run_jjs({"patch": True}, engine)
    assert "-J-Djava.awt.headless=true" in seen["cmd"]
    assert f"-J-Duser.home={tmp_path / 'home'}" in seen["cmd"]
    assert seen["kw"]["encoding"] == "utf-8" and seen["kw"]["errors"] == "replace"
    assert seen["cwd_exists"] and seen["cwd_has_driver"]
    assert str(pathlib.Path(seen["kw"]["cwd"]) / "driver.js") in seen["cmd"]
    assert not pathlib.Path(seen["kw"]["cwd"]).exists()  # cleaned up after the call


def test_cli_flags_and_no_check_flag():
    opts = {o for a in ijc.build_parser()._actions for o in a.option_strings}
    for flag in ("--canaries", "--scan", "--only", "--core-subset", "--full", "--workers", "--keep-log",
                 "--out", "--contract-out", "--core-only", "--force-run-ext", "--jjs", "--jars-dir",
                 "--fiji-dir", "--fake-home", "--fetch-jars"):
        assert flag in opts, flag
    assert "--check" not in opts
    assert ijc.build_parser().parse_args([]).workers == 4


def test_scan_cli_writes_only_where_told(tmp_path):
    before = set(RUNNER.parent.iterdir())
    out = tmp_path / "scan.json"
    assert ijc.main(["--scan", "--out", str(out)]) == 0
    assert out.is_file()
    assert set(RUNNER.parent.iterdir()) == before


# ----------------------------------------------------------------------------- workflow

def test_workflow_exists_is_lf_valid_yaml_and_pins_zulu_8_and_canaries():
    assert WORKFLOW.is_file(), f"missing {WORKFLOW}"
    raw = WORKFLOW.read_bytes()
    assert b"\r\n" not in raw, "ij-conformance.yml must use LF line endings"
    text = raw.decode("utf-8")
    assert "\t" not in text
    try:
        import yaml
    except ImportError:
        yaml = None
    if yaml is not None:
        parsed = yaml.safe_load(text)
        on = parsed["on"] if "on" in parsed else parsed[True]  # YAML 1.1 reads `on` as true
        assert set(on) == {"push", "pull_request", "workflow_dispatch"}
        assert on["workflow_dispatch"]["inputs"]["full_sweep"]["default"] is False
        for trig in ("push", "pull_request"):
            assert "src/pyfiji/ij1/**" in on[trig]["paths"]
            assert "benchmarks/ij_conformance.py" in on[trig]["paths"]
        job = parsed["jobs"]["ij-conformance"]
        assert job["runs-on"] == "ubuntu-latest"
        java = next(
            s
            for s in job["steps"]
            if re.fullmatch(r"actions/setup-java@[0-9a-f]{40}", str(s.get("uses", "")))
        )
        assert java["with"]["distribution"] == "zulu" and str(java["with"]["java-version"]) == "8"
    for action, tag in (
        ("actions/checkout", "v4"),
        ("actions/setup-python", "v5"),
        ("actions/setup-java", "v4"),
        ("actions/upload-artifact", "v4"),
    ):
        assert re.search(
            rf"uses:\s+{re.escape(action)}@[0-9a-f]{{40}}\s+#\s*{re.escape(tag)}\b",
            text,
        ), (action, tag)
    for needle in ("distribution: 'zulu'", "java-version: '8'",
                   "--fetch-jars .ij-jars", "--core-only --canaries", "--core-subset",
                   "--full --workers 4", "--contract-out ij-conformance-report.json",
                   "validate_result_report", "pip install -e .", "full_sweep"):
        assert needle in text, needle


# ----------------------------------------------------------------------------- live

@pytest.mark.fiji_live
def test_live_canaries_and_one_spec(tmp_path):
    out = tmp_path / "rows.json"
    contract = tmp_path / "contract.json"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    p = subprocess.run([sys.executable, str(RUNNER), "--canaries", "--core-only",
                        "--only", "01_nuclei_watershed_count", "--out", str(out),
                        "--contract-out", str(contract)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=env, timeout=900)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    assert "3/3 fatal canaries pass" in p.stdout
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
    assert [r["classification"] for r in rows] == ["MATCH_EXACT"]
    assert validate_result_report(json.loads(contract.read_text(encoding="utf-8"))) == []
