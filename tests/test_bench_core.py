"""The shared benchmark/conformance core: its alias, its determinism, and its two guards.

`src/pyfiji/bench_core.py` is the seam three callers now share — `benchmarks/macro_corpus.py`,
`benchmarks/python_script_corpus.py` and `workflows/run.py`. What this file checks is the
part of that seam a caller cannot check for itself:

* that `fijera.bench_core` and `pyfiji.bench_core` are the **same live module**, and that
  importing it costs no `PySide6` — taken in a fresh subprocess, because `conftest.py`
  imports Qt and this process is already contaminated;
* that the re-exports in `benchmarks.macro_corpus` are the same objects, not copies, so a
  test that mutates `_LOG_CAPTURE` through one name sees it through the other;
* that the two anti-gaming guards actually catch a cheat, which is the only evidence their
  grades mean anything.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys
import tracemalloc

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for _p in (str(SRC), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from pyfiji import bench_core


@pytest.fixture(autouse=True)
def _isolate_runtime():
    """Every test here touches ij1 globals; put them all back."""
    with bench_core.isolated_pyfiji_runtime():
        yield


# ------------------------------------------------------------------ alias & display-free

def test_fijera_bench_core_is_the_same_live_module_as_pyfiji_bench_core():
    import fijera
    import fijera.bench_core as alias

    assert alias.parse_metrics is bench_core.parse_metrics
    assert alias.MacroSpec is bench_core.MacroSpec
    assert alias._LOG_CAPTURE is bench_core._LOG_CAPTURE
    assert fijera.bench_core.CONTRACT_SCHEMA_VERSION == bench_core.CONTRACT_SCHEMA_VERSION

    # Live, not a snapshot: a value set through the alias is set on the canonical module.
    alias._alias_probe = object()
    try:
        assert bench_core._alias_probe is alias._alias_probe
    finally:
        del alias._alias_probe


def test_bench_core_is_in_the_alias_finders_allowed_roots():
    from fijera import _alias

    assert "bench_core" in _alias._ALLOWED_ROOTS


def _subprocess_import_check(script: str) -> subprocess.CompletedProcess:
    import os

    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC)
    env.pop("PYTHONUTF8", None)
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


def test_importing_bench_core_in_a_fresh_interpreter_never_pulls_in_pyside6():
    """Taken in a subprocess: this process already imported Qt through `conftest.py`."""
    proc = _subprocess_import_check(
        "import sys\n"
        "import pyfiji.bench_core as bc\n"
        "import fijera.bench_core\n"
        "bc.assert_no_pyside6_imported()\n"
        "assert not [m for m in sys.modules if m.split('.')[0] == 'PySide6'], "
        "sorted(m for m in sys.modules if m.split('.')[0] == 'PySide6')\n"
        "print('clean')\n"
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "clean" in proc.stdout


def test_assert_no_pyside6_imported_raises_when_pyside6_really_is_loaded():
    pytest.importorskip("PySide6")
    import PySide6  # noqa: F401  (conftest already imported it; this names the dependency)

    with pytest.raises(AssertionError, match="PySide6"):
        bench_core.assert_no_pyside6_imported()


def test_the_provenance_line_opens_with_the_negative_before_a_real_em_dash():
    text = (SRC / "pyfiji" / "bench_core.py").read_text(encoding="utf-8")
    first = text.split("\n")[0]
    assert first.startswith('"""NOT A TRANSCRIPTION — Shared display-free grading, ')


# ------------------------------------------------------------------ synthetic generators

def test_synth_blobs_is_deterministic_per_seed_and_distinct_across_seeds():
    import numpy as np

    a = bench_core.synth_blobs(seed=7, n=6, size=64)
    b = bench_core.synth_blobs(seed=7, n=6, size=64)
    c = bench_core.synth_blobs(seed=8, n=6, size=64)

    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)
    assert a.shape == (64, 64)
    assert a.min() >= 0.0 and a.max() <= 255.0
    assert bench_core.synth_blobs is bench_core._synth_blobs


def test_synth_disc_grid_places_the_same_discs_every_time():
    import numpy as np

    a = bench_core.synth_disc_grid(size=64, centers=[(20, 20, 5, 200)])
    b = bench_core.synth_disc_grid(size=64, centers=[(20, 20, 5, 200)])
    other = bench_core.synth_disc_grid(size=64, centers=[(40, 40, 5, 200)])

    assert np.array_equal(a, b)
    assert not np.array_equal(a, other)
    assert a[20, 20] == 200 and a[0, 0] == 15


def test_u8_and_u16_clip_rather_than_wrap(tmp_path):
    import numpy as np
    import tifffile

    arr = np.array([[-50.0, 10.4, 400.0]])
    assert list(bench_core.u8(arr)[0]) == [0, 10, 255]
    assert bench_core.u16(arr, scale=1.0, offset=0.0)[0][0] == 0

    out = tmp_path / "nested" / "img.tif"
    bench_core.write_tif(out, bench_core.u8(arr))
    assert out.exists()
    assert np.array_equal(tifffile.imread(str(out)), bench_core.u8(arr))


# ------------------------------------------------------------------ runtime isolation + runner

def test_run_single_macro_grades_a_minimal_spec_end_to_end(tmp_path):
    bench_core.ensure_headless_pyfiji()
    bench_core.reset_pyfiji_state()

    def _setup(workdir):
        bench_core.write_tif(workdir / "in.tif", bench_core.u8(bench_core.synth_blobs(seed=3, n=4, size=32)))

    spec = bench_core.MacroSpec(
        id="t_min",
        category="unit",
        title="minimal",
        setup=_setup,
        ijm=(
            'open("{WORKDIR}/in.tif");\n'
            'getDimensions(w, h, c, s, f);\n'
            'print("METRIC width=" + w);\n'
            'print("METRIC height=" + h);\n'
            'close();\n'
        ),
        check=lambda r: (
            (r.metrics.get("width") == "32" and r.metrics.get("height") == "32"),
            f"got {r.metrics}",
        ),
    )

    res = bench_core.run_single_macro(spec, measure_memory=False)
    assert isinstance(res, bench_core.MacroRunResult)
    assert res.errors == [], res.errors
    assert res.passed, res.detail
    assert res.metrics == {"width": "32", "height": "32"}
    assert res.peak_kb is None
    assert res.wall_ms >= 0.0

    rows = bench_core.run_corpus((spec,), measure_memory=False)
    assert len(rows) == 1 and rows[0].passed


def test_memory_pass_check_failure_fails_the_macro():
    def check(result):
        if result.peak_kb is None:
            return True, "timed run OK"
        assert result.workdir.is_dir()
        assert result.metrics == {"value": "1"}
        return False, "second-run mismatch"

    spec = bench_core.MacroSpec(
        "memory_check", "test", "Memory check", lambda _: None, 'print("METRIC value=1");', check
    )
    result = bench_core.run_corpus((spec,))[0]
    assert not result.passed
    assert result.detail == "memory pass check failed: second-run mismatch"
    assert result.peak_kb > 0
    assert not tracemalloc.is_tracing()


def test_memory_pass_macro_error_preserves_caller_trace(monkeypatch):
    from pyfiji.ij1.interpreter import Interpreter

    real_run = Interpreter.run
    calls = []

    def flaky_run(interp, *args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("boom in memory pass")
        return real_run(interp, *args, **kwargs)

    monkeypatch.setattr(Interpreter, "run", flaky_run)
    spec = bench_core.MacroSpec(
        "memory_error", "test", "Memory error", lambda _: None,
        'print("METRIC value=1");', lambda _: (True, "OK"),
    )
    tracemalloc.start(3)
    try:
        sentinel = bytearray(2048)
        result = bench_core.run_single_macro(spec)
        assert not result.passed
        assert "memory pass macro error: RuntimeError: boom in memory pass" == result.detail
        assert result.errors == ["memory pass: RuntimeError: boom in memory pass"]
        assert result.metrics == {"value": "1"}
        assert tracemalloc.is_tracing()
        assert tracemalloc.get_traceback_limit() == 3
        assert tracemalloc.get_object_traceback(sentinel) is not None
    finally:
        tracemalloc.stop()


def test_reset_pyfiji_state_clears_the_shared_capture_lists():
    bench_core.ensure_headless_pyfiji()
    bench_core._LOG_CAPTURE.append("stale")
    bench_core._MACRO_ERRORS.append("stale")
    bench_core.reset_pyfiji_state()
    assert bench_core._LOG_CAPTURE == []
    assert bench_core._MACRO_ERRORS == []


# ------------------------------------------------------------------ metric & kv grammars

def test_parse_metrics_and_parse_kv_result_read_their_own_grammars():
    lines = ["METRIC count=12", "noise", "METRIC mean.area=4.5 ", "METRIC a-b=x"]
    assert bench_core.parse_metrics(lines) == {"count": "12", "mean.area": "4.5", "a-b": "x"}
    assert bench_core.parse_kv_result("w=32 h=16 name=disc") == {"w": "32", "h": "16", "name": "disc"}
    assert bench_core.parse_kv_result(None) == {}
    assert bench_core.parse_kv_result("") == {}


def test_validate_metric_lines_accepts_a_clean_run_and_round_trips_with_parse_metrics():
    lines = ["METRIC count=12", "not a metric", "METRIC mean=4.5", "METRIC count=12"]
    assert bench_core.validate_metric_lines(lines) == []
    assert bench_core.parse_metrics(lines) == {"count": "12", "mean": "4.5"}


@pytest.mark.parametrize("bad, needle", [
    ("METRIC count 12", "malformed"),
    ("METRIC bad key=1", "malformed"),
    ("METRICcount=1", "malformed"),
])
def test_validate_metric_lines_rejects_a_line_that_starts_metric_and_does_not_parse(bad, needle):
    violations = bench_core.validate_metric_lines(["METRIC ok=1", bad])
    assert violations, f"{bad!r} should not be silently dropped"
    assert any(needle in v for v in violations), violations


@pytest.mark.parametrize("lines", [
    ["METRIC count=1", "METRIC count=2"],
    ["METRIC count=1\nMETRIC count=2"],
])
def test_validate_metric_lines_rejects_a_duplicate_key_with_a_conflicting_value(lines):
    violations = bench_core.validate_metric_lines(lines)
    assert any("duplicate" in v and "count" in v for v in violations), violations


# ------------------------------------------------------------------ option-consumption hooks

def test_install_option_consumption_hooks_records_keys_and_restores_the_originals():
    from pyfiji.ij1 import generic_dialog, macro

    orig_get, orig_match = macro.get_value, generic_dialog.is_match

    keys: set[str] = set()
    restore = bench_core.install_option_consumption_hooks(keys)
    try:
        assert macro.get_value is not orig_get
        assert generic_dialog.is_match is not orig_match
        assert macro.get_value("radius=4 count=9", "radius", "0") == "4"
        generic_dialog.is_match("Radius:", " Radius ")
    finally:
        restore()

    assert keys == {"radius"}, keys
    assert macro.get_value is orig_get
    assert generic_dialog.is_match is orig_match


def test_track_option_consumption_yields_the_set_and_unhooks_on_the_exception_path():
    from pyfiji.ij1 import macro

    orig_get = macro.get_value
    with pytest.raises(ZeroDivisionError):
        with bench_core.track_option_consumption() as keys:
            macro.get_value("sigma=2", "sigma", "0")
            assert "sigma" in keys
            raise ZeroDivisionError("boom")
    assert macro.get_value is orig_get


def test_track_option_consumption_fills_a_caller_supplied_set():
    from pyfiji.ij1 import macro

    mine: set[str] = {"preexisting"}
    with bench_core.track_option_consumption(mine) as keys:
        assert keys is mine
        macro.get_value("tolerance=3", "tolerance", "0")
    assert "preexisting" in mine and "tolerance" in mine


# ------------------------------------------------------------------ macro-passthrough guard

_CHEATER = (
    "from ij import IJ\n"
    "IJ.runMacro('newImage(\"a\", \"8-bit black\", 8, 8, 1);')\n"
    "result = 'w=8'\n"
)

_HONEST = (
    "from ij import IJ\n"
    "imp = IJ.createImage('a', '8-bit black', 8, 8, 1)\n"
    "ip = imp.getProcessor()\n"
    "result = 'w=%d h=%d' % (ip.getWidth(), imp.getHeight())\n"
)


def test_scan_python_for_macro_passthrough_flags_the_cheater_and_clears_the_honest_script():
    flagged = bench_core.scan_python_for_macro_passthrough(_CHEATER)
    assert len(flagged) == 1, flagged
    assert "runMacro" in flagged[0] and "line 2" in flagged[0]

    assert bench_core.scan_python_for_macro_passthrough(_HONEST) == []


@pytest.mark.parametrize("snippet, needle", [
    ("IJ.run_macro('x')", "run_macro"),
    ("IJ.runMacroFile('x.ijm')", "runMacroFile"),
    ("mr.run_macro_file('x.ijm', '')", "run_macro_file"),
    ("Interpreter().run(code)", "Interpreter"),
    ("interp.run_batch_macro(code, imp)", "run_batch_macro"),
    ("IJ.runBatchMacro(code, imp)", "runBatchMacro"),
])
def test_scan_python_for_macro_passthrough_knows_both_spellings_of_every_door(snippet, needle):
    flagged = bench_core.scan_python_for_macro_passthrough(snippet)
    assert flagged and any(needle in v for v in flagged), flagged


def test_scan_python_for_macro_passthrough_reports_a_syntax_error_rather_than_raising():
    flagged = bench_core.scan_python_for_macro_passthrough("def (:\n")
    assert flagged and "does not parse" in flagged[0]


def _run_script(code: str):
    from pyfiji.ij1.macro_runner import Macro_Runner

    return Macro_Runner.run_python(code, "")


def test_guard_no_macro_passthrough_catches_the_camelcase_shim_at_run_time():
    bench_core.ensure_headless_pyfiji()
    with pytest.raises(bench_core.MacroPassthroughError, match="run_macro"):
        with bench_core.guard_no_macro_passthrough():
            _run_script(_CHEATER)


def test_guard_no_macro_passthrough_catches_the_snake_case_entry_point_too():
    from pyfiji.ij1.ij import IJ

    bench_core.ensure_headless_pyfiji()
    with pytest.raises(bench_core.MacroPassthroughError):
        with bench_core.guard_no_macro_passthrough():
            IJ.run_macro('newImage("a", "8-bit black", 8, 8, 1);', "")


def test_guard_no_macro_passthrough_lets_an_honest_python_script_through():
    bench_core.ensure_headless_pyfiji()
    bench_core.reset_pyfiji_state()
    try:
        with bench_core.guard_no_macro_passthrough():
            out = _run_script(_HONEST)
    finally:
        bench_core.reset_pyfiji_state()
    assert bench_core.parse_kv_result(out) == {"w": "8", "h": "8"}


def test_guard_no_macro_passthrough_restores_every_hook_even_when_it_fires():
    from pyfiji.ij1.ij import Ij
    from pyfiji.ij1.interpreter import Interpreter
    from pyfiji.ij1.macro_runner import Macro_Runner

    before = [
        Ij.__dict__["run_macro"],
        Ij.__dict__["run_macro_file"],
        Interpreter.__dict__["run"],
        Interpreter.__dict__["run_batch_macro"],
        Macro_Runner.__dict__["run_macro"],
        Macro_Runner.__dict__["run_macro_file"],
    ]
    with pytest.raises(bench_core.MacroPassthroughError):
        with bench_core.guard_no_macro_passthrough():
            Interpreter().run('print("hi");')
    after = [
        Ij.__dict__["run_macro"],
        Ij.__dict__["run_macro_file"],
        Interpreter.__dict__["run"],
        Interpreter.__dict__["run_batch_macro"],
        Macro_Runner.__dict__["run_macro"],
        Macro_Runner.__dict__["run_macro_file"],
    ]
    assert before == after


# ------------------------------------------------------------------ versioned data contracts

def _manifest(**over):
    base = {
        "schema_version": "1.0",
        "template_id": "nuclei-count-01",
        "family": "A",
        "generator": {"name": "synth_blobs", "seed": 101},
        "nl_spec": "Count the nuclei and report the mean area.",
        "evidence_tier": "imagej-verified",
        "release_date": "2026-12-11",
        "source_split": "fresh-heldout",
    }
    base.update(over)
    return base


def _report(**over):
    base = {
        "schema_version": "1.0",
        "fijera_version": "0.5.0",
        "harness_version": "1.0",
        "template_hash": "deadbeef",
        "evidence_tier": "generator-anchored",
        "release_date": "2026-12-11",
        "results": [
            {"template_id": "nuclei-count-01", "seed": 7, "outcome": "pass",
             "metrics": {"count": "12"}, "wall_ms": 14.2, "detail": "ok"},
        ],
    }
    base.update(over)
    return base


def test_the_contract_constants_are_one_version_and_the_documented_vocabularies():
    assert bench_core.CONTRACT_SCHEMA_VERSION == "1.0"
    assert bench_core.EVIDENCE_TIERS == frozenset(
        {"imagej-verified", "generator-anchored", "fijera-trusted"})
    assert bench_core.OUTCOME_KINDS == frozenset(
        {"pass", "wrong", "refused", "absent", "error", "blocked",
         "options-unverified", "env_error"})
    assert bench_core.PIN_FIELDS == (
        "fijera_version", "harness_version", "template_hash", "evidence_tier", "release_date")


def test_pin_quintuple_is_frozen_and_round_trips_into_a_report_payload():
    import dataclasses

    pin = bench_core.PinQuintuple(
        fijera_version="0.5.0", harness_version="1.0", template_hash="deadbeef",
        evidence_tier="fijera-trusted", release_date="2026-12-11")
    with pytest.raises(dataclasses.FrozenInstanceError):
        pin.fijera_version = "9.9.9"
    assert set(pin.as_dict()) == set(bench_core.PIN_FIELDS)
    assert bench_core.validate_result_report(_report(**pin.as_dict(), results=[])) == []


def test_a_valid_manifest_and_a_valid_report_pass_clean():
    assert bench_core.validate_template_manifest(_manifest()) == []
    assert bench_core.validate_result_report(_report()) == []


def test_unknown_metadata_keys_are_tolerated_for_forward_compatibility():
    assert bench_core.validate_template_manifest(_manifest(future_field=["x"])) == []
    assert bench_core.validate_result_report(_report(future_field={"x": 1})) == []


@pytest.mark.parametrize("over, needle", [
    ({"schema_version": "0.9"}, "schema_version"),
    ({"template_id": ""}, "template_id"),
    ({"family": "Z"}, "family"),
    ({"generator": "synth_blobs"}, "generator"),
    ({"generator": {"name": ""}}, "generator.name"),
    ({"nl_spec": "   "}, "nl_spec"),
    ({"evidence_tier": "vibes"}, "evidence_tier"),
    ({"release_date": "11-12-2026"}, "release_date"),
    ({"release_date": "2026-13-45"}, "release_date"),
    ({"source_split": "private"}, "source_split"),
    ({"compare_keys": "count"}, "compare_keys"),
    ({"compare_keys": ["count", ""]}, "compare_keys"),
    ({"compare_tol": 0}, "compare_tol"),
    ({"compare_tol": "1e-3"}, "compare_tol"),
    ({"edit_distance_cap": -1}, "edit_distance_cap"),
    ({"edit_distance_cap": 1.5}, "edit_distance_cap"),
])
def test_validate_template_manifest_names_the_field_it_rejected(over, needle):
    violations = bench_core.validate_template_manifest(_manifest(**over))
    assert violations, f"{over} should not validate"
    assert any(needle in v for v in violations), violations


def test_validate_template_manifest_refuses_a_non_dict():
    assert bench_core.validate_template_manifest(["nope"]) == ["manifest must be a dict, got list"]


@pytest.mark.parametrize("field", bench_core.PIN_FIELDS)
def test_a_report_missing_any_pin_quintuple_field_fails_by_name(field):
    payload = _report()
    del payload[field]
    violations = bench_core.validate_result_report(payload)
    assert any(field in v and "missing" in v for v in violations), violations


@pytest.mark.parametrize("field", bench_core.PIN_FIELDS)
def test_a_report_with_an_empty_pin_quintuple_field_fails_by_name(field):
    violations = bench_core.validate_result_report(_report(**{field: "  "}))
    assert any(field in v for v in violations), violations


def test_a_report_with_an_invalid_evidence_tier_or_release_date_fails():
    assert any("evidence_tier" in v
               for v in bench_core.validate_result_report(_report(evidence_tier="vibes")))
    assert any("release_date" in v
               for v in bench_core.validate_result_report(_report(release_date="yesterday")))


@pytest.mark.parametrize("row, needle", [
    ({"template_id": "", "seed": 1, "outcome": "pass", "metrics": {}}, "template_id"),
    ({"template_id": "t", "seed": "1", "outcome": "pass", "metrics": {}}, "seed"),
    ({"template_id": "t", "seed": True, "outcome": "pass", "metrics": {}}, "seed"),
    ({"template_id": "t", "seed": 1, "outcome": "timeout", "metrics": {}}, "outcome"),
    ({"template_id": "t", "seed": 1, "outcome": "pass", "metrics": []}, "metrics"),
    ({"template_id": "t", "seed": 1, "outcome": "pass", "metrics": {}, "wall_ms": -1}, "wall_ms"),
    ({"template_id": "t", "seed": 1, "outcome": "pass", "metrics": {}, "detail": 7}, "detail"),
])
def test_validate_result_report_names_the_bad_row_and_field(row, needle):
    violations = bench_core.validate_result_report(_report(results=[row]))
    assert violations, f"{row} should not validate"
    assert any("results[0]" in v and needle in v for v in violations), violations


@pytest.mark.parametrize("outcome", sorted(bench_core.OUTCOME_KINDS))
def test_every_documented_outcome_is_accepted_including_env_error_and_options_unverified(outcome):
    row = {"template_id": "t", "seed": 1, "outcome": outcome, "metrics": {}}
    assert bench_core.validate_result_report(_report(results=[row])) == []


def test_validate_result_report_refuses_a_non_dict_and_a_non_list_results():
    assert bench_core.validate_result_report("nope") == ["report must be a dict, got str"]
    violations = bench_core.validate_result_report(_report(results={}))
    assert any("results must be a list" in v for v in violations), violations


# ------------------------------------------------------------------ the corpora re-export it

def test_macro_corpus_re_exports_the_live_objects_rather_than_copies():
    import benchmarks.macro_corpus as mc

    assert mc._LOG_CAPTURE is bench_core._LOG_CAPTURE
    assert mc._MACRO_ERRORS is bench_core._MACRO_ERRORS
    assert mc.isolated_pyfiji_runtime is bench_core.isolated_pyfiji_runtime
    assert mc.ensure_headless_pyfiji is bench_core.ensure_headless_pyfiji
    assert mc.reset_pyfiji_state is bench_core.reset_pyfiji_state
    assert mc.parse_metrics is bench_core.parse_metrics
    assert mc.MacroSpec is bench_core.MacroSpec
    assert mc.MacroRunResult is bench_core.MacroRunResult
    assert mc.run_single_macro is bench_core.run_single_macro
    assert mc.compare_with_headless_fiji is bench_core.compare_with_headless_fiji
    assert mc.FijiCompareRow is bench_core.FijiCompareRow
    assert mc.DEFAULT_JJS is bench_core.DEFAULT_JJS

    # `_LOG_CAPTURE` is a mutable list shared by reference, which is what lets a test
    # that imported the name from the corpus still see a run's output.
    mc._LOG_CAPTURE.append("probe")
    try:
        assert bench_core._LOG_CAPTURE[-1] == "probe"
    finally:
        mc._LOG_CAPTURE.remove("probe")


def test_python_script_corpus_takes_its_parser_and_isolation_from_bench_core():
    import benchmarks.python_script_corpus as pc

    assert pc.parse_result is bench_core.parse_kv_result
    assert pc.isolated_pyfiji_runtime is bench_core.isolated_pyfiji_runtime
    assert pc.ensure_headless_pyfiji is bench_core.ensure_headless_pyfiji
    assert pc.reset_pyfiji_state is bench_core.reset_pyfiji_state
    assert pc.parse_result("ok=1 name=x") == {"ok": "1", "name": "x"}


def test_macro_corpus_run_corpus_still_defaults_to_its_own_240_macros():
    import inspect

    import benchmarks.macro_corpus as mc

    default = inspect.signature(mc.run_corpus).parameters["specs"].default
    assert default is mc.MACROS
    assert len(mc.MACROS) == 240


def test_workflows_run_installs_the_shared_option_hook():
    source = (ROOT / "workflows" / "run.py").read_text(encoding="utf-8")
    assert "bench_core.install_option_consumption_hooks(KEYS_SEEN)" in source
    assert "def get_value(options, key, default_value):" not in source
