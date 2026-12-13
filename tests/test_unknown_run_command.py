"""`run("<unknown>")` stops the macro with ij1's error instead of passing silently.

ij1 1.54p, measured headless (`.scratch/gate0/m2/canaries.json`'s `canary_unknown_cmd` and
`probe_unknown_cmd_msg`): `Executer.runCommand`'s ladder ends in
`IJ.error("Unrecognized command: \\"" + cmd + "\\"")` (`Executer.java:179-180`), and because
`IJ.run(interp, …)` (`IJ.java:335-339`) has set `macroInterpreter`, that error becomes
`Interpreter.abort(msg)` — `Macro Error: Unrecognized command: "<cmd>" in line N`, the
macro stops before its next statement, and `IJ.getErrorMessage()` is `null`.

A plain cancel — `Macro.abort()` with no `IJ.error` behind it — is the other arm: silent
`MacroCanceled`, never `MacroError`.
"""
from __future__ import annotations

import pytest

from pyfiji import bench_core
from pyfiji.ij1 import executer, macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroCanceled, MacroError
from pyfiji.ij1.window_manager import WindowManager


def _clear():
    macro.reset_abort()
    IJ.last_error_message = None
    IJ.logs.clear()


@pytest.fixture(autouse=True)
def _clean_state():
    _clear()
    yield
    _clear()
    Interpreter.set_batch_mode(False)
    WindowManager.reset()
    WindowManager.set_temp_current_image(None)


def _spec(ijm: str) -> bench_core.MacroSpec:
    return bench_core.MacroSpec(
        id="unknown_run_command",
        category="test",
        title="unknown run command",
        setup=lambda _workdir: None,
        ijm=ijm,
        check=lambda res: (res.metrics == {"ok": "1"}, f"metrics={res.metrics}"),
    )


def test_the_ladder_ends_in_ij_error_and_still_returns_none():
    assert executer.else_branch("No Such Command", repeating=False) is None
    assert IJ.last_error_message == 'Unrecognized command: "No Such Command"'
    assert IJ.logs == ['<<error>> Unrecognized command: "No Such Command"']
    assert macro.aborted() is True


def test_a_one_argument_unknown_run_is_a_macro_error_that_stops_the_macro():
    with pytest.raises(MacroError) as exc:
        Interpreter().run('run("No Such Command"); print("METRIC ok=1");')
    assert type(exc.value) is MacroError
    assert 'Unrecognized command: "No Such Command"' in exc.value.message
    assert exc.value.line_number == 1
    assert IJ.last_error_message is None
    assert macro.aborted() is False
    assert "METRIC ok=1" not in IJ.logs


def test_a_two_argument_unknown_run_aborts_the_same_way():
    with pytest.raises(MacroError) as exc:
        Interpreter().run(
            'run("Definitely Unknown Command XYZ", "foo=1");\nprint("METRIC ok=1");')
    assert 'Unrecognized command: "Definitely Unknown Command XYZ"' in exc.value.message
    assert IJ.last_error_message is None
    assert "METRIC ok=1" not in IJ.logs


def test_the_bench_runner_reports_it_as_a_failure_not_a_refusal():
    res = bench_core.run_single_macro(
        _spec('run("No Such Command"); print("METRIC ok=1");'), measure_memory=False)
    assert res.passed is False
    assert res.errors
    assert not any("NotTranscribed" in e for e in res.errors)
    assert res.metrics == {}


def test_a_plain_abort_is_a_silent_cancel_and_ignores_a_stale_message(monkeypatch):
    monkeypatch.setattr(executer.Executer, "run", lambda self: macro.abort())
    IJ.last_error_message = "stale message from an earlier call"
    with pytest.raises(MacroCanceled) as exc:
        Interpreter().run('run("Anything"); print("METRIC ok=1");')
    assert type(exc.value) is MacroCanceled
    assert not isinstance(exc.value, MacroError)
    assert IJ.last_error_message is None
    assert macro.aborted() is False
    assert "METRIC ok=1" not in IJ.logs


def test_a_command_that_errors_without_aborting_keeps_the_previous_message(monkeypatch):
    """No abort: the earlier message is put back, and nothing is raised."""
    monkeypatch.setattr(executer.Executer, "run", lambda self: None)
    IJ.last_error_message = "earlier"
    Interpreter().run('run("Anything"); print("after");')
    assert IJ.logs == ["after"]
    assert IJ.last_error_message == "earlier"


def test_a_built_in_command_still_runs_to_the_end():
    res = bench_core.run_single_macro(
        _spec('newImage("t", "8-bit ramp", 32, 32, 1);\n'
              'run("Gaussian Blur...", "sigma=1");\n'
              'print("METRIC ok=1");'),
        measure_memory=False)
    assert res.errors == []
    assert res.metrics == {"ok": "1"}
    assert res.passed is True
