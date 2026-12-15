"""Tests for the batch-close gate: `.claude/exec/batch-gate` and `batch_gate_report.py`.

Every scenario runs the real gate script under Git Bash, through the real
`.claude/exec/py` wrapper, against a throwaway git repository built in `tmp_path`. The
stub repository has its own `tests/` and stub `tools/` sweeps, so nothing here ever runs
against the real checkout. Its `.venv` is a junction to the project venv, unlinked in a
`finally` before pytest cleans `tmp_path` (a cleanup that followed the junction would
delete the real venv).
"""
from __future__ import annotations

import ast
import json
import os
import pathlib
import shutil
import subprocess
import sys
import textwrap
import time
from dataclasses import dataclass

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
EXEC = REPO / ".claude" / "exec"
BATCH_GATE = EXEC / "batch-gate"
REPORT = EXEC / "batch_gate_report.py"
PY_WRAPPER = EXEC / "py"
GIT_BASH = pathlib.Path(r"C:\Program Files\Git\bin\bash.exe")
VENV = pathlib.Path(sys.prefix)
GATE_TIMEOUT = 240  # seconds; the outer cap on one whole gate run

PHASES = ("collection", "test_execution", "terminal_reporting", "sessionfinish",
          "session_teardown")


def _bash_exe() -> str | None:
    if GIT_BASH.exists():
        return str(GIT_BASH)
    return shutil.which("bash")


BASH = _bash_exe()

needs_gate_env = pytest.mark.skipif(
    os.name != "nt" or BASH is None or sys.prefix == sys.base_prefix
    or not (VENV / "Scripts" / "python.exe").is_file(),
    reason="the gate runs under Git Bash against the project venv on Windows",
)


# --------------------------------------------------------------------------------------
# Static checks on the two gate files.
# --------------------------------------------------------------------------------------

@pytest.mark.parametrize("path", [BATCH_GATE, REPORT, PY_WRAPPER], ids=lambda p: p.name)
def test_gate_files_use_lf_only(path):
    raw = path.read_bytes()
    assert b"\r\n" not in raw, f"{path.name} must use LF line endings, not CRLF"
    assert b"\r" not in raw, f"{path.name} carries a stray CR"


def test_batch_gate_parses_under_bash_n(tmp_path):
    assert BASH is not None, "no bash to check batch-gate with"
    proc = subprocess.run([BASH, "-n", str(BATCH_GATE)], cwd=str(tmp_path),
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    text = BATCH_GATE.read_text(encoding="utf-8")
    assert text.startswith("#!/usr/bin/env bash\n")
    assert "-p batch_gate_report" in text
    assert "--reconcile" in text


def test_batch_gate_report_parses_as_python():
    tree = ast.parse(REPORT.read_text(encoding="utf-8"), filename=str(REPORT))
    names = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    assert {"pytest_configure", "reconcile", "kill_orphan", "main", "GateRecorder"} <= names


# --------------------------------------------------------------------------------------
# The stub repository.
# --------------------------------------------------------------------------------------

_TOOL_STUB = '''\
"""Stub sweep for the batch-gate tests: exit with STUB_<NAME>_RC, optionally damage the ledger."""
import os
import pathlib
import sys

name = pathlib.Path(__file__).stem
mode = os.environ.get("STUB_CORRUPT_LEDGER", "") if name == "check_sweep" else ""
if mode:
    ledger = pathlib.Path(os.environ["STUB_GATE_OUT"]) / "pytest-ledger.jsonl"
    data = ledger.read_bytes()
    if mode == "no_trailing_newline":
        ledger.write_bytes(data.rstrip(b"\\n"))
    elif mode == "corrupt_json":
        lines = data.splitlines(keepends=True)
        lines.insert(len(lines) // 2, b'{"event": "report", "nodeid": \\n')
        ledger.write_bytes(b"".join(lines))
    elif mode == "no_session_finish":
        lines = data.splitlines(keepends=True)
        ledger.write_bytes(b"".join(ln for ln in lines if b'"session_finish"' not in ln))
    else:
        sys.exit(f"unknown STUB_CORRUPT_LEDGER mode {mode!r}")
print(f"{name}: stub")
sys.exit(int(os.environ.get(f"STUB_{name.upper()}_RC", "0")))
'''


@dataclass
class GateRun:
    rc: int
    stdout: str
    stderr: str
    out: pathlib.Path
    verdict: dict
    completion: dict

    def text(self, name: str) -> str:
        path = self.out / name
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    def lines(self, name: str) -> list[str]:
        return [ln for ln in self.text(name).splitlines() if ln]

    def ledger_events(self) -> list[dict]:
        events = []
        for line in self.text("pytest-ledger.jsonl").splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                pass
        return events

    def explain(self) -> str:
        return (f"rc={self.rc}\nverdict={json.dumps(self.verdict, indent=1)}\n"
                f"completion={json.dumps(self.completion, indent=1)}\n"
                f"summary.txt:\n{self.text('summary.txt')}\n"
                f"timeline.txt:\n{self.text('timeline.txt')}\n"
                f"pytest.log:\n{self.text('pytest.log')[-3000:]}\n"
                f"stderr:\n{self.stderr[-2000:]}")


class StubRepo:
    def __init__(self, root: pathlib.Path, out: pathlib.Path) -> None:
        self.root = root
        self.out = out

    def write(self, rel: str, text: str) -> pathlib.Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8", newline="\n")
        return path

    def known_red(self, *nodeids: str) -> None:
        body = "# known reds for the stub\n" + "".join(
            f"{n}  # authorized for the batch-gate test\n" for n in nodeids)
        self.write(".claude/ralph/known-red.txt", body)

    def run_gate(self, cap: int | None = None, **env_extra: str) -> GateRun:
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("PYTEST_", "BATCH_GATE_", "STUB_"))
               and k not in ("PYTHONPATH", "PYTHONUTF8")}
        env["STUB_GATE_OUT"] = str(self.out)
        if cap is not None:
            env["BATCH_GATE_PYTEST_CAP"] = str(cap)
        env.update(env_extra)
        gate = self.root / ".claude" / "exec" / "batch-gate"
        proc = subprocess.run(
            [BASH, gate.as_posix(), self.root.as_posix(), self.out.as_posix()],
            cwd=str(self.root), env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=GATE_TIMEOUT)

        def load(name: str) -> dict:
            path = self.out / name
            return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

        return GateRun(proc.returncode, proc.stdout, proc.stderr, self.out,
                       load("gate-verdict.json"), load("pytest-completion.json"))


def _make_junction(link: pathlib.Path, target: pathlib.Path) -> None:
    proc = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def _unlink_junction(link: pathlib.Path) -> None:
    if os.path.lexists(link):
        os.rmdir(link)  # removes the junction itself, never the target's contents
    assert not os.path.lexists(link), f"junction {link} survived its unlink"


def _pid_alive(pid: int) -> bool:
    probe = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True)
    return f'"{pid}"' in probe.stdout


def _kill_leftovers(out: pathlib.Path) -> None:
    """Best effort: end any stub pytest a failed scenario left behind."""
    ledger = out / "pytest-ledger.jsonl"
    if not ledger.is_file():
        return
    for line in ledger.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("event") == "session_start" and isinstance(event.get("pid"), int):
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(event["pid"])],
                           capture_output=True)


@pytest.fixture
def stub(tmp_path):
    root = tmp_path / "stub"
    out = tmp_path / "gate-out"
    repo = StubRepo(root, out)
    (root / "src" / "pyfiji").mkdir(parents=True)
    repo.write("src/pyfiji/__init__.py", '"""Stub package for the batch-gate tests."""\n')
    repo.write("pytest.ini", "[pytest]\n")
    repo.write(".gitignore", ".venv\n")
    repo.write("tests/__init__.py", "")
    repo.known_red()
    for name in ("check_sweep", "check_clauses", "redaction_sweep"):
        repo.write(f"tools/{name}.py", _TOOL_STUB)
    exec_dir = root / ".claude" / "exec"
    exec_dir.mkdir(parents=True, exist_ok=True)
    for src in (PY_WRAPPER, BATCH_GATE, REPORT):
        (exec_dir / src.name).write_bytes(src.read_bytes())
    git = subprocess.run(["git", "init", "-q", str(root)], capture_output=True, text=True)
    assert git.returncode == 0, git.stderr
    junction = root / ".venv"
    _make_junction(junction, VENV)
    try:
        yield repo
    finally:
        try:
            _kill_leftovers(out)
        finally:
            _unlink_junction(junction)
    assert (VENV / "Scripts" / "python.exe").is_file(), "the project venv went missing"


PASSING_TESTS = """\
def test_one():
    assert 1 + 1 == 2


def test_two():
    assert "gate"
"""

KNOWN_RED_TESTS = """\
import pytest


def test_green():
    assert True


@pytest.mark.parametrize("value", ["a b", "c"])
def test_param(value):
    assert value == "c"
"""
KNOWN_PARAM_RED = "tests/test_known.py::test_param[a b]"

MIXED_TESTS = """\
import pytest


@pytest.fixture
def broken_setup():
    raise RuntimeError("setup blew up")


@pytest.fixture
def broken_teardown():
    yield
    raise RuntimeError("teardown blew up")


def test_green():
    assert True


@pytest.mark.parametrize("value", ["a b"])
def test_known_call(value):
    assert value == "c"


def test_known_setup(broken_setup):
    pass


def test_new_call():
    assert 0, "a brand-new failure"


def test_new_setup(broken_setup):
    pass


def test_new_teardown(broken_teardown):
    pass
"""


# --------------------------------------------------------------------------------------
# Scenarios.
# --------------------------------------------------------------------------------------

@needs_gate_env
def test_clean_pass(stub):
    stub.write("tests/test_clean.py", PASSING_TESTS)
    run = stub.run_gate()
    assert run.verdict.get("verdict") == "PASS", run.explain()
    assert run.rc == 0, run.explain()
    assert run.verdict["exit_code"] == 0
    assert run.verdict["unexpected_count"] == 0
    assert run.verdict["pytest_raw_rc"] == 0
    assert run.completion["session_finished"] is True
    assert run.completion["hang_after_session"] is False
    assert run.completion["collected_count"] == 2
    assert run.completion["completed_node_count"] == 2
    assert run.completion["unreconciled"] == []
    phases = run.completion["phases_secs"]
    for phase in PHASES:
        assert phase in phases, f"phase {phase} missing from {phases}"
        assert phases[phase] >= 0
    assert run.lines("unexpected-reds.txt") == []
    summary = run.text("summary.txt")
    assert "verdict: PASS (exit 0" in summary
    assert summary.rstrip().endswith("DONE")
    steps = run.verdict["steps"]
    assert set(steps) == {"pytest", "check_sweep", "check_clauses", "redaction_sweep"}
    assert all(s["rc"] == 0 for s in steps.values()), steps


@needs_gate_env
def test_authorized_known_red_with_spaced_param_id_passes(stub):
    stub.write("tests/test_known.py", KNOWN_RED_TESTS)
    stub.known_red(KNOWN_PARAM_RED)
    run = stub.run_gate()
    assert run.verdict.get("verdict") == "PASS_WITH_KNOWN_REDS", run.explain()
    assert run.rc == 0, run.explain()
    assert run.verdict["unexpected_count"] == 0
    assert run.verdict["known_red_count"] >= 1
    assert run.verdict["pytest_raw_rc"] == 1
    assert KNOWN_PARAM_RED in run.verdict["known_reds_seen"]
    assert run.completion["log_reds"] == [KNOWN_PARAM_RED]
    assert run.completion["ledger_reds"] == [KNOWN_PARAM_RED]
    assert run.lines("unexpected-reds.txt") == []
    assert run.lines("pytest-failed.txt") == [KNOWN_PARAM_RED]


@needs_gate_env
def test_unexpected_red_fails(stub):
    stub.write("tests/test_clean.py", PASSING_TESTS)
    stub.write("tests/test_new.py", """\
        def test_regressed():
            assert 2 + 2 == 5
        """)
    run = stub.run_gate()
    assert run.verdict.get("verdict") == "FAIL", run.explain()
    assert run.rc != 0, run.explain()
    assert run.verdict["unexpected_count"] == 1
    assert run.lines("unexpected-reds.txt") == ["tests/test_new.py::test_regressed"]


@needs_gate_env
def test_mixed_known_and_unexpected_reds_fail_listing_only_the_unexpected(stub):
    stub.write("tests/test_mixed.py", MIXED_TESTS)
    known = ["tests/test_mixed.py::test_known_call[a b]",
             "tests/test_mixed.py::test_known_setup"]
    stub.known_red(*known)
    run = stub.run_gate()
    assert run.verdict.get("verdict") == "FAIL", run.explain()
    assert run.rc != 0, run.explain()
    unexpected = ["tests/test_mixed.py::test_new_call",
                  "tests/test_mixed.py::test_new_setup",
                  "tests/test_mixed.py::test_new_teardown"]
    assert run.lines("unexpected-reds.txt") == unexpected, run.explain()
    assert run.verdict["unexpected_count"] == 3
    assert sorted(run.verdict["known_reds_seen"]) == known
    assert run.completion["failed_count"] == 2  # the two call failures
    assert run.completion["error_count"] == 3  # two setup errors, one teardown error
    assert run.verdict["pytest_raw_rc"] == 1


@needs_gate_env
def test_empty_collection_is_incomplete(stub):
    stub.write("tests/test_nothing.py", '"""No tests here."""\n')
    run = stub.run_gate()
    assert run.verdict.get("verdict") == "INCOMPLETE", run.explain()
    assert run.rc != 0, run.explain()
    assert run.completion["collected_count"] == 0
    assert any("empty collection" in r for r in run.verdict["reasons"]), run.explain()


@needs_gate_env
def test_timeout_before_summary_is_incomplete_and_keeps_its_reds(stub):
    stub.write("tests/test_hang.py", """\
        import time


        def test_a_fails_first():
            assert False, "red before the hang"


        def test_b_hangs():
            time.sleep(120)
        """)
    t0 = time.monotonic()
    run = stub.run_gate(cap=10)
    elapsed = time.monotonic() - t0
    assert run.verdict.get("verdict") == "INCOMPLETE", run.explain()
    assert run.rc != 0, run.explain()
    assert run.verdict["pytest_raw_rc"] == 124, run.explain()
    assert run.completion["timed_out"] is True
    assert run.completion["session_finished"] is False
    assert run.completion["hang_after_session"] is False
    assert elapsed < 105, f"the gate took {elapsed:.0f}s past a 10s pytest cap"
    # The red that ran before the deadline survives the kill.
    red = "tests/test_hang.py::test_a_fails_first"
    assert red in run.completion["ledger_reds"], run.explain()
    assert run.lines("unexpected-reds.txt") == [red], run.explain()
    events = run.ledger_events()
    assert any(e.get("event") == "report" and e.get("nodeid") == red
               and e.get("outcome") == "failed" for e in events), events
    # No orphan pytest outlives the gate.
    pids = [e["pid"] for e in events if e.get("event") == "session_start"]
    assert pids, run.explain()
    assert not _pid_alive(pids[0]), f"stub pytest pid {pids[0]} survived the gate"


@needs_gate_env
def test_hang_after_sessionfinish_is_incomplete(stub):
    stub.write("tests/test_clean.py", PASSING_TESTS)
    stub.write("tests/conftest.py", """\
        import time


        def pytest_unconfigure(config):
            time.sleep(120)  # a reconciler fixture that never lets go
        """)
    run = stub.run_gate(cap=10)
    assert run.verdict.get("verdict") == "INCOMPLETE", run.explain()
    assert run.rc != 0, run.explain()
    assert run.completion["session_finished"] is True, run.explain()
    assert run.completion["hang_after_session"] is True, run.explain()
    assert run.verdict["pytest_raw_rc"] in (124, 137), run.explain()
    assert run.verdict["unexpected_count"] == 0
    pids = [e["pid"] for e in run.ledger_events() if e.get("event") == "session_start"]
    assert pids and not _pid_alive(pids[0]), "the hung stub pytest survived the gate"


@needs_gate_env
@pytest.mark.parametrize("mode", ["no_trailing_newline", "corrupt_json", "no_session_finish"])
def test_truncated_ledger_is_incomplete(stub, mode):
    stub.write("tests/test_clean.py", PASSING_TESTS)
    run = stub.run_gate(STUB_CORRUPT_LEDGER=mode)
    assert run.verdict.get("verdict") == "INCOMPLETE", run.explain()
    assert run.rc != 0, run.explain()
    assert run.verdict["steps"]["check_sweep"]["rc"] == 0, run.explain()
    reasons = " | ".join(run.verdict["reasons"])
    if mode == "no_session_finish":
        assert "no session_finish" in reasons, reasons
    else:
        assert run.completion["ledger_truncated"] is True, run.explain()
        assert "truncated or corrupt" in reasons, reasons


@needs_gate_env
@pytest.mark.parametrize("sweep", ["check_sweep", "check_clauses", "redaction_sweep"])
def test_failed_sweep_step_fails_a_green_pytest(stub, sweep):
    stub.write("tests/test_clean.py", PASSING_TESTS)
    run = stub.run_gate(**{f"STUB_{sweep.upper()}_RC": "1"})
    assert run.verdict.get("verdict") == "FAIL", run.explain()
    assert run.rc != 0, run.explain()
    assert run.verdict["pytest_raw_rc"] == 0
    assert run.verdict["unexpected_count"] == 0
    assert run.verdict["steps"][sweep]["rc"] == 1
    assert f"step {sweep} rc=1" in run.verdict["fail_reasons"], run.explain()


# --------------------------------------------------------------------------------------
# Worktree-known-red `--check` tools in the check_sweep step (fail closed).
# --------------------------------------------------------------------------------------

sys.path.insert(0, str(EXEC))
import batch_gate_report as bgr

WORKTREE_KNOWN_RED = EXEC / "worktree-known-red.txt"

_SWEEP_HEADER = """\
EVERY --check IN THIS REPO, RUN -- declared beside measured (#196)

  3 tools in tools/*.py take --check, derived from the tree.

  tool                     measured   exit   sec      declared
"""


def _sweep_log(rows: dict[str, str], fails: list[str]) -> str:
    text = _SWEEP_HEADER
    for tool, outcome in rows.items():
        code = "0" if outcome == "green" else "1"
        text += f"  {tool:<24} {outcome:<10} {code:6} 0.1\n"
    text += "\n  green         1  prefs_isolation\n\n"
    for fail in fails:
        text += f"  FAIL  {fail}\n"
    return text


def _undeclared(tool: str, outcome: str = "red") -> str:
    return (f"undeclared: {tool} --check is {outcome} (exit 1) and declares no "
            "BARE_CHECK -- boom")


def _reconcile_sweep(tmp_path, log_text, rc=1, known_text=None):
    out = tmp_path / "out"
    out.mkdir()
    (out / "steps.tsv").write_text(
        f"pytest\t0\t1\ncheck_sweep\t{rc}\t1\ncheck_clauses\t0\t1\nredaction_sweep\t0\t1\n",
        encoding="utf-8", newline="\n")
    (out / "check_sweep.log").write_text(log_text, encoding="utf-8", newline="\n")
    node = "tests/t.py::test_a"
    events = [{"event": "session_start", "pid": 1},
              {"event": "collection_finish", "count": 1},
              {"event": "report", "nodeid": node, "when": "teardown", "outcome": "passed"},
              {"event": "session_finish", "exit_status": 0}]
    (out / "pytest-ledger.jsonl").write_text(
        "".join(json.dumps(e) + "\n" for e in events), encoding="utf-8", newline="\n")
    (out / "pytest-collected.txt").write_text(node + "\n", encoding="utf-8", newline="\n")
    (out / "pytest-phase-timings.json").write_text(json.dumps({
        "session_finished": True, "exit_status": 0, "collected_count": 1,
        "completed_node_count": 1, "failed_count": 0, "error_count": 0}),
        encoding="utf-8", newline="\n")
    known = tmp_path / "known.txt"
    known.write_text(known_text if known_text is not None
                     else WORKTREE_KNOWN_RED.read_text(encoding="utf-8"),
                     encoding="utf-8", newline="\n")
    return bgr.reconcile(out, [known])


def test_known_check_sweep_reds_parse_real_file_and_structured_lines(tmp_path):
    assert bgr.read_known_check_sweep_reds([WORKTREE_KNOWN_RED]) == ["session_witness"]
    known = bgr.read_known_reds([WORKTREE_KNOWN_RED])
    assert "session_witness" not in known
    assert not any(k.startswith("check_sweep") for k in known)
    multi = tmp_path / "multi.txt"
    multi.write_text("# `--check` tools red in a worktree:\n#   prefs_isolation, session_witness\n",
                     encoding="utf-8", newline="\n")
    assert bgr.read_known_check_sweep_reds([multi]) == ["prefs_isolation", "session_witness"]
    assert bgr.read_known_reds([multi]) == []
    extra = tmp_path / "extra.txt"
    extra.write_text("check_sweep:alpha\ncheck_sweep : beta  # why\n"
                     "tests/t.py::test_x\n# check_clauses then reports x, y\n",
                     encoding="utf-8", newline="\n")
    assert bgr.read_known_check_sweep_reds([extra]) == ["alpha", "beta"]
    assert bgr.read_known_reds([extra]) == ["tests/t.py::test_x"]


def test_known_check_sweep_red_is_pass_with_known_reds(tmp_path):
    log = _sweep_log({"session_witness": "red", "prefs_isolation": "green"},
                     [_undeclared("session_witness")])
    gate = _reconcile_sweep(
        tmp_path, log,
        known_text="# `--check` tools red in a worktree:\n#   prefs_isolation, session_witness\n")
    assert gate["verdict"] == "PASS_WITH_KNOWN_REDS", gate
    assert gate["exit_code"] == 0
    assert gate["check_sweep_explained"] is True
    assert gate["check_sweep_known_reds_seen"] == ["session_witness"]
    assert gate["check_sweep_known_reds_now_passing"] == ["prefs_isolation"]
    assert gate["check_sweep_unexpected_reds"] == []
    assert any("check_sweep known reds" in ln for ln in bgr.summary_lines(gate))


def test_undeclared_check_sweep_red_fails(tmp_path):
    log = _sweep_log({"port_barrier": "red"}, [_undeclared("port_barrier")])
    gate = _reconcile_sweep(tmp_path, log)
    assert gate["verdict"] == "FAIL" and gate["exit_code"] == 1
    assert gate["check_sweep_unexpected_reds"] == ["port_barrier"]


def test_mixed_declared_and_undeclared_check_sweep_reds_fail(tmp_path):
    log = _sweep_log({"session_witness": "red", "port_barrier": "red"},
                     [_undeclared("session_witness"), _undeclared("port_barrier")])
    gate = _reconcile_sweep(tmp_path, log)
    assert gate["verdict"] == "FAIL" and gate["exit_code"] == 1
    assert gate["check_sweep_unexpected_reds"] == ["port_barrier"]
    assert gate["check_sweep_explained"] is False


@pytest.mark.parametrize("extra", ["undeclined: x --check declined 'y'",
                                   "traceback: boom",
                                   _undeclared("session_witness", "refused")])
def test_other_check_sweep_fail_clause_fails_even_when_declared(tmp_path, extra):
    log = _sweep_log({"session_witness": "red"},
                     [_undeclared("session_witness"), extra])
    gate = _reconcile_sweep(tmp_path, log)
    assert gate["verdict"] == "FAIL" and gate["exit_code"] == 1


def test_crashed_declared_check_sweep_tool_fails(tmp_path):
    log = _sweep_log({"session_witness": "threw"}, ["crashed: session_witness --check threw"])
    gate = _reconcile_sweep(tmp_path, log)
    assert gate["verdict"] == "FAIL" and gate["exit_code"] == 1
    assert gate["check_sweep_unexpected_reds"] == ["session_witness"]


@pytest.mark.parametrize("log", ["check_sweep: stub\n", "", "  session_witness  red  1  2.8\n",
                                 _SWEEP_HEADER + "  session_witness  red  1  2.8\n"])
def test_unparseable_check_sweep_log_fails_closed(tmp_path, log):
    gate = _reconcile_sweep(tmp_path, log)
    assert gate["verdict"] == "FAIL" and gate["exit_code"] == 1
    assert gate["check_sweep_explained"] is False


_E2E_SWEEP_STUB = '''\
import sys
print("""EVERY --check IN THIS REPO, RUN -- declared beside measured (#196)

  tool                     measured   exit   sec      declared
  session_witness          red        1      2.8
  prefs_isolation          green      0      0.1

  FAIL  undeclared: session_witness --check is red (exit 1) and declares no BARE_CHECK -- x""")
sys.exit(1)
'''


@needs_gate_env
def test_gate_passes_with_known_red_check_sweep_end_to_end(stub):
    stub.write("tests/test_clean.py", PASSING_TESTS)
    stub.write("tools/check_sweep.py", _E2E_SWEEP_STUB)
    stub.write(".claude/exec/worktree-known-red.txt",
               "# `--check` tools red in a worktree:\n#   prefs_isolation, session_witness\n")
    run = stub.run_gate()
    assert run.rc == 0, run.explain()
    assert run.verdict["verdict"] == "PASS_WITH_KNOWN_REDS", run.explain()
    assert run.verdict["check_sweep_known_reds_seen"] == ["session_witness"]
