"""Evidence and verdict for `scripts/exec/batch-gate`.

Two roles in one file, so the format the plugin writes and the format the reconciler
reads cannot drift apart:

1. A pytest plugin, loaded ONLY by batch-gate (`-p batch_gate_report` after it puts this
   folder on sys.path). It does nothing unless BATCH_GATE_OUT names an output folder.
   It writes, into that folder:
     pytest-ledger.jsonl        one JSON object per line, flushed as it happens: the
                                session start (with the pid), the collection, every
                                setup/call/teardown report, collection errors, internal
                                errors, and finally the session finish. Failures are
                                fsynced, so a run killed mid-way still names its reds.
     pytest-collected.txt       the collected node ids, one per line.
     pytest-phase-timings.json  in-process phase seconds (collection, test execution,
                                pytest_sessionfinish, terminal reporting, session teardown
                                where the Qt fixtures die) and the completion sentinel:
                                session_finished, collected_count, completed_node_count,
                                failed_count, error_count, exit_status.
   With BATCH_GATE_DEADLINE_EPOCH set, a daemon watchdog ends the process with rc 124 at
   that wall-clock time, so a hung run cannot outlive the gate and keep writing.

2. A command line, run by batch-gate after its four steps:
     python batch_gate_report.py --reconcile OUT [--known-red FILE ...]
   reads OUT/steps.tsv (name, rc, seconds per step), the ledger, the timings, pytest.log
   and the known-red lists, and writes unexpected-reds.txt, pytest-failed.txt,
   known-red-all.txt, pytest-completion.json and gate-verdict.json. It prints summary
   lines for summary.txt and exits 0 on PASS / PASS_WITH_KNOWN_REDS, 1 on FAIL /
   INCOMPLETE.

     python batch_gate_report.py --kill-orphan OUT
   ends the pytest process the ledger names if it is still alive (used after a timeout).
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor

try:  # The reconciler does not need pytest; the plugin does.
    import pytest
except ImportError:  # pragma: no cover - the gate always runs under the venv
    pytest = None

LEDGER = "pytest-ledger.jsonl"
COLLECTED = "pytest-collected.txt"
TIMINGS = "pytest-phase-timings.json"
STEPS = "steps.tsv"
PYTEST_LOG = "pytest.log"
GATE_STEPS = ("pytest", "check_sweep", "check_clauses", "redaction_sweep")
TIMEOUT_RCS = (124, 137)  # `timeout` itself, and `timeout -k` after SIGKILL
WATCHDOG_RC = 124
DEFAULT_AUTO_WORKERS_CAP = 4
SHARDS_DIR = "shards"
SHARD_PIDS = "pids.json"
SHARD_PLAN = "plan.json"
DEFAULT_IGNORE_TESTS = ("tests/test_launch_provenance.py",)

#: Measured approximate wall-clock durations (seconds) for the heaviest non-Qt test files,
#: used as LPT scheduling weights instead of raw file byte size so slow small-file suites
#: (e.g. `test_macro_corpus.py`, `test_cli_tiers1_3.py`) do not pile onto the same shard.
DEFAULT_SHARD_DURATION_WEIGHTS: dict[str, float] = {
    "tests/test_surface_plotter.py": 110.0,
    "tests/test_macro_corpus.py": 95.0,
    "tests/test_batch_gate_w13.py": 65.0,
    "tests/test_wave3_arch_ci.py": 55.0,
    "tests/test_cli_tiers1_3.py": 45.0,
    "tests/test_macro_language.py": 40.0,
    "tests/test_mechanism_reach.py": 35.0,
    "tests/test_join_keys.py": 30.0,
    "tests/test_silent_arms.py": 28.0,
    "tests/test_command_survey.py": 28.0,
    "tests/test_macro_fork.py": 25.0,
    "tests/test_v070_transpiler_parity.py": 25.0,
    "tests/test_options_census.py": 22.0,
    "tests/test_empty_cells.py": 22.0,
    "tests/test_menus.py": 20.0,
    "tests/test_prose_pins.py": 18.0,
    "tests/test_static_writers.py": 18.0,
    "tests/test_claim_audit.py": 18.0,
    "tests/test_scale_perf_capabilities.py": 16.0,
    "tests/test_rank_filters.py": 15.0,
    "tests/test_z_projector.py": 15.0,
    "tests/test_gaussian_blur.py": 15.0,
    "tests/test_line_citations.py": 15.0,
    "tests/test_port_barrier.py": 12.0,
    "tests/test_results_table_reference.py": 12.0,
    "tests/test_session_need.py": 12.0,
    "tests/test_image_census.py": 12.0,
    "tests/test_menu_census.py": 12.0,
    "tests/test_write_census.py": 12.0,
    "tests/test_window_census.py": 12.0,
    "tests/test_macro_corpus_b36.py": 8.0,
    "tests/test_macro_corpus_b37.py": 8.0,
    "tests/test_macro_corpus_b38.py": 8.0,
    "tests/test_macro_corpus_b39.py": 8.0,
    "tests/test_macro_corpus_b40.py": 8.0,
    "tests/test_macro_corpus_b41.py": 8.0,
}

#: Module prefixes whose import implies a test touches Qt (`QApplication`,
#: `MainWindow`, `QClipboard`, native menu/font probes, or `pyfiji.ui`).
_QT_IMPORT_PREFIXES = (
    "PySide6",
    "shiboken6",
    "pyfiji.ui",
    "fiji_rows",
    "tests.fiji_rows",
    "clipboard_fidelity",
    "tools.clipboard_fidelity",
    "dialogpos_survey",
    "tools.dialogpos_survey",
    "hinting_sweep",
    "tools.hinting_sweep",
    "menuband",
    "tools.menuband",
    "menupopup",
    "tools.menupopup",
    "menutree",
    "tools.menutree",
    "native_menubar",
    "tools.native_menubar",
    "qt_origins",
    "tools.qt_origins",
    "text_diff",
    "tools.text_diff",
    "toolbar_diff",
    "tools.toolbar_diff",
)
_QT_FIXTURES = frozenset({"app", "qapp", "qtbot", "real_fonts"})
_QT_HELPER_SYMBOLS = frozenset({
    "compare_trees",
    "live_refusals",
    "pane_backlog",
    "pane_keys",
    "pane_mechanism",
    "pane_pyfiji",
    "pane_tickets",
    "pyfiji_rows",
    "pyfiji_tree",
    "report_converse",
    "report_mechanism_queue",
    "_flush_leaked_qt_widgets",
})


# --------------------------------------------------------------------------------------
# Node ids: one normaliser for the ledger, pytest.log and the known-red lists.
# --------------------------------------------------------------------------------------

def normalize_nodeid(text: str) -> str:
    """The node id at the start of `text`, with whatever follows it dropped.

    A parametrized id keeps everything up to its matching `]`, spaces included
    (`t.py::test[a b] - AssertionError` -> `t.py::test[a b]`). Any other id ends at the
    first whitespace (known-red lines carry free text after the id).
    """
    text = text.strip()
    if not text or text.startswith("#"):
        return ""
    head = text.split(None, 1)[0]
    if "[" not in head:
        return head.replace("\\", "/").removeprefix("./")
    start = text.index("[")
    depth = 0
    for i in range(start, len(text)):
        ch = text[i]
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return text[: i + 1].replace("\\", "/").removeprefix("./")
    # Unbalanced brackets: cut at pytest's " - " message separator, else keep the line.
    return text.split(" - ", 1)[0].rstrip().replace("\\", "/").removeprefix("./")


def read_known_reds(paths: list[pathlib.Path]) -> list[str]:
    ids: set[str] = set()
    for path in paths:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if _SWEEP_DECL.match(stripped):
                continue
            nodeid = normalize_nodeid(stripped)
            if nodeid:
                ids.add(nodeid)
    return sorted(ids)


_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_SWEEP_DECL = re.compile(r"^check_sweep\s*:")
_SWEEP_STRUCTURED = re.compile(r"^check_sweep\s*:\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:#.*)?$")
_SWEEP_TRIGGER = "`--check` tools red in a worktree"


def read_known_check_sweep_reds(paths: list[pathlib.Path]) -> list[str]:
    """`--check` tools declared red in a worktree, from `check_sweep:<tool>` lines and
    from the single `#   a, b` comment line right after the trigger comment line."""
    tools: set[str] = set()
    for path in paths:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines):
            stripped = line.strip()
            m = _SWEEP_STRUCTURED.match(stripped)
            if m:
                tools.add(m.group(1))
                continue
            if stripped.startswith("#") and _SWEEP_TRIGGER in stripped \
                    and i + 1 < len(lines):
                nxt = lines[i + 1].strip()
                if not nxt.startswith("#"):
                    continue
                tokens = [t.strip() for t in nxt[1:].split(",")]
                if tokens and all(_IDENT.match(t) for t in tokens):
                    tools.update(tokens)
    return sorted(tools)


_SWEEP_OUTCOMES = ("green", "red", "refused", "not-run", "threw", "timed-out")
_SWEEP_ROW = re.compile(r"^  ([A-Za-z_][A-Za-z0-9_]*)\s+(" + "|".join(_SWEEP_OUTCOMES)
                        + r")\s+(\S+)\s+(\S+)")
_SWEEP_UNDECLARED = re.compile(r"^undeclared: ([A-Za-z_][A-Za-z0-9_]*) --check is red \(")


def parse_check_sweep_log(log_text: str, rc: int | None = None) -> dict:
    """Fail-closed reading of the check_sweep step's output."""
    rows: dict[str, str] = {}
    fail_lines: list[str] = []
    in_table = False
    for raw in log_text.splitlines():
        line = raw.rstrip("\r\n")
        words = line.split()
        if words[:4] == ["tool", "measured", "exit", "sec"]:
            in_table = True
            continue
        if in_table:
            m = _SWEEP_ROW.match(line)
            if m:
                rows[m.group(1)] = m.group(2)
        if line.startswith("  FAIL  "):
            fail_lines.append(line[len("  FAIL  "):].strip())
    red_tools = sorted(t for t, o in rows.items() if o == "red")
    green_tools = sorted(t for t, o in rows.items() if o == "green")
    crashed_tools = sorted(t for t, o in rows.items() if o in ("threw", "timed-out"))
    undeclared_fail_tools: list[str] = []
    other_fail_lines: list[str] = []
    for text in fail_lines:
        m = _SWEEP_UNDECLARED.match(text)
        if m:
            undeclared_fail_tools.append(m.group(1))
        else:
            other_fail_lines.append(text)
    parsed = bool(in_table and rows and (rc == 0 or fail_lines))
    return {"parsed": parsed, "rows": rows, "red_tools": red_tools,
            "green_tools": green_tools, "crashed_tools": crashed_tools,
            "fail_lines": fail_lines,
            "undeclared_fail_tools": sorted(set(undeclared_fail_tools)),
            "other_fail_lines": other_fail_lines}


_SUMMARY_HEADER = re.compile(r"^=+ short test summary info =+$")
_RED_LINE = re.compile(r"^(FAILED|ERROR) (.+)$")


def parse_log_reds(log_text: str) -> tuple[bool, list[str]]:
    """(summary section present, node ids on its FAILED/ERROR lines).

    Only the last "short test summary info" section counts: a captured stdout that
    happens to print "FAILED x" inside a traceback is not a red.
    """
    lines = log_text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if _SUMMARY_HEADER.match(line.strip()):
            start = i + 1
    if start is None:
        return False, []
    reds: set[str] = set()
    for line in lines[start:]:
        m = _RED_LINE.match(line.rstrip("\r\n"))
        if m:
            nodeid = normalize_nodeid(m.group(2))
            if nodeid:
                reds.add(nodeid)
    return True, sorted(reds)


# --------------------------------------------------------------------------------------
# The pytest plugin.
# --------------------------------------------------------------------------------------

def _short_longrepr(report) -> str:
    crash = getattr(getattr(report, "longrepr", None), "reprcrash", None)
    text = getattr(crash, "message", None) or str(getattr(report, "longrepr", "") or "")
    return text[:500]


def _write_json_atomic(path: pathlib.Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


class GateRecorder:
    """Writes the ledger and phase timings for one pytest session."""

    def __init__(self, out: pathlib.Path) -> None:
        self.out = out
        out.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._ledger = open(out / LEDGER, "w", encoding="utf-8", newline="\n")
        self.t_start = time.perf_counter()
        self.phases: dict[str, float] = {}
        self._marks: dict[str, float] = {}
        self.collected: list[str] = []
        self.completed: set[str] = set()
        self.failed: set[str] = set()
        self.errored: set[str] = set()
        self.collect_errors: list[str] = []
        self.internal_errors = 0
        self.exit_status: int | None = None
        self.session_finished = False
        self.unconfigured = False
        self.write_timings()

    def record(self, event: dict, durable: bool = False) -> None:
        event = {"t": round(time.perf_counter() - self.t_start, 4), **event}
        line = json.dumps(event, sort_keys=True) + "\n"
        with self._lock:
            if self._ledger.closed:
                return
            self._ledger.write(line)
            self._ledger.flush()
            if durable:
                try:
                    os.fsync(self._ledger.fileno())
                except OSError:
                    pass

    def write_timings(self) -> None:
        data = {
            "phases_secs": {k: round(v, 4) for k, v in self.phases.items()},
            "session_finished": self.session_finished,
            "unconfigured": self.unconfigured,
            "collected_count": len(self.collected),
            "completed_node_count": len(self.completed),
            "failed_count": len(self.failed),
            "error_count": len(self.errored),
            "collect_error_count": len(self.collect_errors),
            "internal_error_count": self.internal_errors,
            "exit_status": self.exit_status,
            "pid": os.getpid(),
            "elapsed_secs": round(time.perf_counter() - self.t_start, 4),
        }
        with self._lock:
            _write_json_atomic(self.out / TIMINGS, data)

    def _phase(self, name: str, t0: float) -> None:
        self.phases[name] = self.phases.get(name, 0.0) + (time.perf_counter() - t0)

    def start_watchdog(self, deadline_epoch: float) -> None:
        def run() -> None:
            delay = deadline_epoch - time.time()
            if delay > 0:
                time.sleep(delay)
            self.record({"event": "watchdog_timeout", "deadline_epoch": deadline_epoch},
                        durable=True)
            os._exit(WATCHDOG_RC)

        threading.Thread(target=run, name="batch-gate-watchdog", daemon=True).start()

    @pytest.hookimpl(trylast=True) if pytest else (lambda f: f)
    def pytest_sessionstart(self, session) -> None:
        self._marks["collection"] = time.perf_counter()
        self.record({"event": "session_start", "pid": os.getpid(),
                     "argv": list(sys.argv)}, durable=True)
        setupstate = getattr(session, "_setupstate", None)
        teardown = getattr(setupstate, "teardown_exact", None)
        if teardown is not None:
            recorder = self

            def timed_teardown(*args, **kwargs):
                # Session-scoped fixtures (the Qt application among them) die here.
                t0 = time.perf_counter()
                try:
                    return teardown(*args, **kwargs)
                finally:
                    if args and args[0] is None:
                        recorder._phase("session_teardown", t0)

            try:
                setupstate.teardown_exact = timed_teardown
            except AttributeError:  # pragma: no cover - slotted in some future pytest
                pass

    def pytest_collectreport(self, report) -> None:
        if report.failed:
            self.collect_errors.append(report.nodeid)
            self.record({"event": "collect_error", "nodeid": report.nodeid,
                         "longrepr": _short_longrepr(report)}, durable=True)

    def pytest_collection_finish(self, session) -> None:
        t0 = self._marks.get("collection", self.t_start)
        self._phase("collection", t0)
        self.collected = [item.nodeid for item in session.items]
        (self.out / COLLECTED).write_text(
            "".join(n + "\n" for n in self.collected), encoding="utf-8", newline="\n")
        self.record({"event": "collection_finish", "count": len(self.collected)},
                    durable=True)
        self.write_timings()

    @pytest.hookimpl(wrapper=True, tryfirst=True) if pytest else (lambda f: f)
    def pytest_runtestloop(self, session):
        t0 = time.perf_counter()
        try:
            return (yield)
        finally:
            self._phase("test_execution", t0)
            self.record({"event": "runtestloop_finish"})
            self.write_timings()

    def pytest_runtest_logreport(self, report) -> None:
        failed = report.outcome == "failed"
        event = {"event": "report", "nodeid": report.nodeid, "when": report.when,
                 "outcome": report.outcome,
                 "duration": round(getattr(report, "duration", 0.0), 4)}
        if hasattr(report, "wasxfail"):
            event["wasxfail"] = True
        if failed:
            event["longrepr"] = _short_longrepr(report)
            if report.when == "call":
                self.failed.add(report.nodeid)
            else:
                self.errored.add(report.nodeid)
        if report.when == "teardown":
            self.completed.add(report.nodeid)
        self.record(event, durable=failed)

    def pytest_internalerror(self, excrepr, excinfo) -> None:
        self.internal_errors += 1
        self.record({"event": "internal_error", "message": str(excrepr)[:2000]},
                    durable=True)

    @pytest.hookimpl(wrapper=True, tryfirst=True) if pytest else (lambda f: f)
    def pytest_terminal_summary(self, terminalreporter, exitstatus, config):
        t0 = time.perf_counter()
        try:
            return (yield)
        finally:
            self._phase("terminal_reporting", t0)

    @pytest.hookimpl(wrapper=True, tryfirst=True) if pytest else (lambda f: f)
    def pytest_sessionfinish(self, session, exitstatus):
        t0 = time.perf_counter()
        self.record({"event": "sessionfinish_start", "exit_status": int(exitstatus)})
        try:
            return (yield)
        finally:
            self._phase("sessionfinish", t0)
            self.exit_status = int(session.exitstatus)
            self.session_finished = True
            self.record({
                "event": "session_finish",
                "exit_status": self.exit_status,
                "collected_count": len(self.collected),
                "completed_node_count": len(self.completed),
                "failed_count": len(self.failed),
                "error_count": len(self.errored),
            }, durable=True)
            self.write_timings()

    @pytest.hookimpl(trylast=True) if pytest else (lambda f: f)
    def pytest_unconfigure(self, config) -> None:
        self.unconfigured = True
        self.write_timings()
        with self._lock:
            self._ledger.close()


def pytest_configure(config) -> None:
    out = os.environ.get("BATCH_GATE_OUT")
    if not out:
        return
    recorder = GateRecorder(pathlib.Path(out))
    deadline = os.environ.get("BATCH_GATE_DEADLINE_EPOCH")
    if deadline:
        recorder.start_watchdog(float(deadline))
    config.pluginmanager.register(recorder, "batch_gate_recorder")


# --------------------------------------------------------------------------------------
# The reconciler.
# --------------------------------------------------------------------------------------

def read_steps(out: pathlib.Path) -> dict[str, dict]:
    steps: dict[str, dict] = {}
    try:
        lines = (out / STEPS).read_text(encoding="utf-8").splitlines()
    except OSError:
        return steps
    for line in lines:
        parts = line.split("\t")
        if len(parts) >= 3 and parts[1].lstrip("-").isdigit():
            steps[parts[0]] = {"rc": int(parts[1]),
                               "secs": int(parts[2]) if parts[2].isdigit() else None}
    return steps


def read_ledger(path: pathlib.Path) -> dict:
    """Parse the ledger; a line that does not parse marks it truncated."""
    info = {"present": path.is_file(), "truncated": False, "events": []}
    if not info["present"]:
        return info
    raw = path.read_bytes().decode("utf-8", errors="replace")
    if raw and not raw.endswith("\n"):
        info["truncated"] = True
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            info["events"].append(json.loads(line))
        except ValueError:
            info["truncated"] = True
    return info


def reconcile(out: pathlib.Path, known_red_files: list[pathlib.Path],
              pytest_cap: int | None = None) -> dict:
    steps = read_steps(out)
    ledger = read_ledger(out / LEDGER)
    try:
        timings = json.loads((out / TIMINGS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        timings = None
    try:
        log_text = (out / PYTEST_LOG).read_text(encoding="utf-8", errors="replace")
    except OSError:
        log_text = ""

    events = ledger["events"]
    collection = [e for e in events if e.get("event") == "collection_finish"]
    finish = [e for e in events if e.get("event") == "session_finish"]
    collect_errors = sorted({normalize_nodeid(e.get("nodeid", "")) or "<collection>"
                             for e in events if e.get("event") == "collect_error"})
    internal_errors = [e for e in events if e.get("event") == "internal_error"]
    watchdog = any(e.get("event") == "watchdog_timeout" for e in events)
    completed, failed, errored = set(), set(), set()
    for e in events:
        if e.get("event") != "report":
            continue
        nodeid = normalize_nodeid(e.get("nodeid", ""))
        if e.get("when") == "teardown":
            completed.add(nodeid)
        if e.get("outcome") == "failed":
            (failed if e.get("when") == "call" else errored).add(nodeid)
    ledger_reds = failed | errored | set(collect_errors)
    collected_count = collection[-1].get("count") if collection else None
    try:
        collected_ids = {normalize_nodeid(n) for n in
                         (out / COLLECTED).read_text(encoding="utf-8").splitlines() if n}
    except OSError:
        collected_ids = set()

    summary_present, log_reds = parse_log_reds(log_text)
    known = read_known_reds(known_red_files)
    known_set = set(known)
    known_sweep_set = set(read_known_check_sweep_reds(known_red_files))
    try:
        sweep_text = (out / "check_sweep.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        sweep_text = ""
    reds = sorted(ledger_reds | set(log_reds))  # fail closed: either source counts
    unexpected = [r for r in reds if r not in known_set]
    known_seen = [r for r in reds if r in known_set]
    known_passing = sorted(n for n in known_set
                           if n in collected_ids and n in completed and n not in reds)

    pytest_step = steps.get("pytest")
    pytest_rc = pytest_step["rc"] if pytest_step else None
    sentinel = bool(timings and timings.get("session_finished") is True)
    exit_status = timings.get("exit_status") if timings else None

    incomplete: list[str] = []
    fail: list[str] = []
    unreconciled: list[str] = []

    sweep_step = steps.get("check_sweep")
    sweep = parse_check_sweep_log(sweep_text, sweep_step["rc"] if sweep_step else None)
    red_set = set(sweep["red_tools"])
    check_sweep_explained = bool(
        sweep_step is not None and sweep_step["rc"] != 0
        and sweep_step["rc"] not in TIMEOUT_RCS
        and sweep["parsed"] and known_sweep_set
        and sweep["red_tools"] and sweep["fail_lines"]
        and not sweep["crashed_tools"] and not sweep["other_fail_lines"]
        and red_set <= known_sweep_set
        and set(sweep["undeclared_fail_tools"]) <= known_sweep_set)
    sweep_known_seen = sorted(red_set & known_sweep_set)
    sweep_unexpected = sorted((red_set - known_sweep_set) | set(sweep["crashed_tools"]))
    sweep_now_passing = sorted(known_sweep_set & set(sweep["green_tools"]))

    for name in GATE_STEPS:
        step = steps.get(name)
        if step is None:
            incomplete.append(f"step {name} has no recorded rc")
        elif step["rc"] in TIMEOUT_RCS:
            incomplete.append(f"step {name} timed out (rc={step['rc']})")
        elif name == "check_sweep" and check_sweep_explained:
            continue
        elif name != "pytest" and step["rc"] != 0:
            fail.append(f"step {name} rc={step['rc']}")
    if watchdog:
        incomplete.append("pytest watchdog fired at the deadline")
    if not ledger["present"]:
        incomplete.append(f"{LEDGER} is missing")
    elif ledger["truncated"]:
        incomplete.append(f"{LEDGER} is truncated or corrupt")
    elif not finish and sentinel:
        incomplete.append(f"{LEDGER} has no session_finish record (truncated)")
    if not sentinel:
        incomplete.append(f"no completion sentinel (session_finished) in {TIMINGS}")

    if collect_errors:
        fail.append(f"{len(collect_errors)} collection error(s)")
    if internal_errors:
        fail.append(f"{len(internal_errors)} pytest internal error(s)")
    if unexpected:
        fail.append(f"{len(unexpected)} unexpected red(s)")

    if sentinel and not collect_errors and not internal_errors:
        if not collected_count:
            incomplete.append("empty collection: no tests collected")
        elif len(completed) != collected_count:
            unreconciled.append(f"{len(completed)} of {collected_count} collected tests "
                                "completed")
        if exit_status in (2, 4, 5) and collected_count:
            unreconciled.append(f"pytest session exit_status={exit_status}")
    if sentinel and timings:
        for key, mine in (("collected_count", collected_count or 0),
                          ("completed_node_count", len(completed)),
                          ("failed_count", len(failed)), ("error_count", len(errored))):
            if timings.get(key) != mine:
                unreconciled.append(f"timings {key}={timings.get(key)} but ledger says "
                                    f"{mine}")
        if pytest_rc is not None and pytest_rc not in TIMEOUT_RCS \
                and exit_status is not None and pytest_rc != exit_status:
            unreconciled.append(f"pytest process rc={pytest_rc} but the session ended "
                                f"with exit_status={exit_status} (crash at exit?)")
        if pytest_rc == 0 and reds:
            unreconciled.append("pytest rc=0 but reds were recorded")
        if pytest_rc == 1 and not reds:
            unreconciled.append("pytest rc=1 but no red was recorded")
        if ledger_reds - set(log_reds) and not internal_errors:
            missing = sorted(ledger_reds - set(log_reds))
            unreconciled.append(f"{len(missing)} ledger red(s) absent from pytest.log's "
                                f"summary: {missing[:5]}")
        if set(log_reds) - ledger_reds:
            missing = sorted(set(log_reds) - ledger_reds)
            unreconciled.append(f"{len(missing)} pytest.log red(s) absent from the "
                                f"ledger: {missing[:5]}")
    incomplete_hard = list(incomplete)
    if not (collect_errors or internal_errors):
        incomplete += unreconciled

    if incomplete_hard or (incomplete and not fail):
        verdict = "INCOMPLETE"
    elif fail:
        verdict = "FAIL"
    elif incomplete:
        verdict = "INCOMPLETE"
    elif reds:
        verdict = "PASS_WITH_KNOWN_REDS"
    else:
        verdict = "PASS"
    if verdict == "PASS" and check_sweep_explained:
        verdict = "PASS_WITH_KNOWN_REDS"
    if verdict in ("PASS", "PASS_WITH_KNOWN_REDS") and any(
            steps[s]["rc"] != 0 for s in GATE_STEPS
            if s != "pytest" and not (s == "check_sweep" and check_sweep_explained)):
        verdict = "FAIL"
    exit_code = 0 if verdict in ("PASS", "PASS_WITH_KNOWN_REDS") else 1

    completion = {
        "pytest_step_rc": pytest_rc,
        "pytest_step_secs": pytest_step["secs"] if pytest_step else None,
        "pytest_cap_secs": pytest_cap,
        "timed_out": bool(pytest_rc in TIMEOUT_RCS or watchdog),
        "session_finished": sentinel,
        "hang_after_session": bool(sentinel and (pytest_rc in TIMEOUT_RCS or watchdog)),
        "exit_status": exit_status,
        "ledger_present": ledger["present"],
        "ledger_truncated": ledger["truncated"],
        "ledger_events": len(events),
        "collected_count": collected_count,
        "completed_node_count": len(completed),
        "failed_count": len(failed),
        "error_count": len(errored),
        "collect_errors": collect_errors,
        "internal_error_count": len(internal_errors),
        "log_summary_present": summary_present,
        "log_reds": log_reds,
        "ledger_reds": sorted(ledger_reds),
        "unreconciled": unreconciled,
        "phases_secs": (timings or {}).get("phases_secs", {}),
        "known_reds_now_passing": known_passing,
    }
    gate = {
        "verdict": verdict,
        "exit_code": exit_code,
        "reasons": (incomplete if verdict == "INCOMPLETE" else fail) or [],
        "fail_reasons": fail,
        "incomplete_reasons": incomplete,
        "steps": steps,
        "pytest_raw_rc": pytest_rc,
        "reds": reds,
        "unexpected_reds": unexpected,
        "unexpected_count": len(unexpected),
        "known_reds_seen": known_seen,
        "known_red_count": len(known_seen),
        "known_red_files": [str(p) for p in known_red_files],
        "check_sweep_known_reds_seen": sweep_known_seen,
        "check_sweep_unexpected_reds": sweep_unexpected,
        "check_sweep_known_reds_now_passing": sweep_now_passing,
        "check_sweep_explained": check_sweep_explained,
    }
    for name, ids in (("pytest-failed.txt", reds), ("known-red-all.txt", known),
                      ("unexpected-reds.txt", unexpected)):
        (out / name).write_text("".join(i + "\n" for i in ids),
                                encoding="utf-8", newline="\n")
    _write_json_atomic(out / "pytest-completion.json", completion)
    _write_json_atomic(out / "gate-verdict.json", gate)
    return gate


def summary_lines(gate: dict) -> list[str]:
    lines = [f"verdict: {gate['verdict']} (exit {gate['exit_code']}; "
             f"pytest raw rc={gate['pytest_raw_rc']})",
             f"unexpected pytest reds: {gate['unexpected_count']} "
             "(listed in unexpected-reds.txt)",
             f"known reds seen: {gate['known_red_count']}"]
    seen = gate.get("check_sweep_known_reds_seen") or []
    passing = gate.get("check_sweep_known_reds_now_passing") or []
    if seen or passing:
        lines.append(f"check_sweep known reds seen: {seen}; now passing: {passing}")
    lines += [f"reason: {r}" for r in gate["reasons"]]
    return lines


def _kill_pid_tree(pid: int) -> str:
    if os.name == "nt":
        probe = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                               capture_output=True, text=True)
        if "python" not in probe.stdout.lower():
            return f"pid {pid} not running"
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
        return f"killed pid {pid}"
    try:
        os.kill(pid, 9)
    except OSError:
        return f"pid {pid} not running"
    return f"killed pid {pid}"


def kill_orphan(out: pathlib.Path) -> str:
    ledger = read_ledger(out / LEDGER)
    serial_pids = [e.get("pid") for e in ledger["events"]
                   if e.get("event") == "session_start" and isinstance(e.get("pid"), int)]
    shards_root = out / SHARDS_DIR
    if not shards_root.is_dir():
        if not serial_pids:
            return "no pid in ledger"
        return _kill_pid_tree(serial_pids[0])

    pids: list[int] = []
    seen: set[int] = set()

    def _add_pid(val: object) -> None:
        if isinstance(val, int) and val > 0 and val != os.getpid() and val not in seen:
            seen.add(val)
            pids.append(val)

    pids_path = shards_root / SHARD_PIDS
    if pids_path.is_file():
        try:
            raw_pids = json.loads(pids_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw_pids = {}
        if isinstance(raw_pids, dict):
            for val in raw_pids.values():
                _add_pid(val)
        elif isinstance(raw_pids, list):
            for val in raw_pids:
                _add_pid(val)

    for shard_ledger_path in sorted(shards_root.glob(f"*/{LEDGER}")):
        shard_ledger = read_ledger(shard_ledger_path)
        for event in shard_ledger["events"]:
            if event.get("event") == "session_start":
                _add_pid(event.get("pid"))

    for pid in serial_pids:
        _add_pid(pid)

    if not pids:
        return "no pid in ledger"
    return "; ".join(_kill_pid_tree(pid) for pid in pids)


# --------------------------------------------------------------------------------------
# Parallel non-Qt sharding, static Qt classification, and fail-closed shard merging.
# --------------------------------------------------------------------------------------

def resolve_worker_count(raw: str | int | None, *, cpu_count: int | None = None) -> int:
    """Parse ``BATCH_GATE_WORKERS`` (``None``/``""`` -> 1, ``"auto"`` -> bounded CPUs, or N >= 1)."""
    if raw is None:
        return 1
    if isinstance(raw, bool):
        raise ValueError(f"invalid worker count: {raw!r}")
    if isinstance(raw, int):
        if raw < 1:
            raise ValueError(f"worker count must be >= 1, got {raw}")
        return raw
    text = str(raw).strip().lower()
    if not text:
        return 1
    if text == "auto":
        cpus = (os.cpu_count() or 1) if cpu_count is None else cpu_count
        return max(1, min(DEFAULT_AUTO_WORKERS_CAP, max(1, int(cpus))))
    try:
        val = int(text)
    except ValueError as exc:
        raise ValueError(
            f"invalid BATCH_GATE_WORKERS value {raw!r}; expected positive integer or 'auto'"
        ) from exc
    if val < 1:
        raise ValueError(f"worker count must be >= 1, got {val}")
    return val


def _matches_qt_module(module_name: str) -> bool:
    return any(
        module_name == prefix or module_name.startswith(prefix + ".")
        for prefix in _QT_IMPORT_PREFIXES
    )


def _is_fixture_decorator(dec: ast.expr) -> bool:
    if isinstance(dec, ast.Name):
        return dec.id == "fixture"
    if isinstance(dec, ast.Attribute):
        return dec.attr == "fixture"
    if isinstance(dec, ast.Call):
        return _is_fixture_decorator(dec.func)
    return False


def classify_test_file_uses_qt(
    path: str | os.PathLike[str] | None = None,
    *,
    source: str | None = None,
) -> bool:
    """Statically classify whether a pytest file touches Qt / ``QApplication``.

    Uses pure :mod:`ast` inspection so zero-Qt suites asserting
    ``"PySide6" not in sys.modules`` are not misclassified as Qt suites. Files
    that fail to parse return ``True`` (routed conservatively to the serial Qt shard).
    """
    if source is None:
        if path is None:
            raise ValueError("Provide either path or source")
        file_path = pathlib.Path(path)
        filename = str(file_path)
        text = file_path.read_text(encoding="utf-8", errors="replace")
    else:
        filename = "<source>" if path is None else str(path)
        text = source

    try:
        tree = ast.parse(text, filename=filename)
    except SyntaxError:
        return True

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _matches_qt_module(alias.name):
                    return True
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if _matches_qt_module(mod):
                return True
            if mod == "pyfiji" and any(alias.name == "ui" for alias in node.names):
                return True
            if mod in ("", "tests", "tools") and any(
                _matches_qt_module(alias.name) for alias in node.names
            ):
                return True
        elif isinstance(node, ast.Call):
            func = node.func
            fn_name = (
                func.attr
                if isinstance(func, ast.Attribute)
                else (func.id if isinstance(func, ast.Name) else "")
            )
            if fn_name in ("importorskip", "import_module", "__import__"):
                if (
                    node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                    and _matches_qt_module(node.args[0].value)
                ):
                    return True
            elif fn_name == "usefixtures":
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and arg.value in _QT_FIXTURES:
                        return True
        elif isinstance(node, ast.Attribute):
            if node.attr in _QT_HELPER_SYMBOLS:
                return True
            if (
                node.attr == "qt"
                and isinstance(node.value, ast.Attribute)
                and node.value.attr == "mark"
            ):
                return True
        elif isinstance(node, ast.Name):
            if node.id in _QT_HELPER_SYMBOLS:
                return True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_") or any(
                _is_fixture_decorator(d) for d in node.decorator_list
            ):
                for arg in node.args.args + node.args.kwonlyargs:
                    if arg.arg in _QT_FIXTURES:
                        return True

    return False


def discover_test_files(
    root: pathlib.Path,
    *,
    ignore: Sequence[str] = DEFAULT_IGNORE_TESTS,
    subset: Sequence[str] | None = None,
) -> list[str]:
    """Return sorted POSIX paths (relative to ``root``) of ``tests/test_*.py`` files."""
    root_resolved = root.resolve()
    if subset:
        selected: set[str] = set()
        for raw in subset:
            cand = pathlib.Path(raw)
            full = cand if cand.is_absolute() else (root_resolved / cand)
            full_resolved = full.resolve()
            if not full_resolved.is_file():
                raise FileNotFoundError(f"Requested test subset file not found: {raw}")
            try:
                rel = full_resolved.relative_to(root_resolved).as_posix()
            except ValueError:
                rel = full_resolved.as_posix()
            selected.add(rel)
        return sorted(selected)

    ignored = {p.replace("\\", "/").removeprefix("./") for p in ignore}
    tests_dir = root_resolved / "tests"
    if not tests_dir.is_dir():
        return []
    found: list[str] = []
    for path in sorted(tests_dir.rglob("test_*.py")):
        rel = path.relative_to(root_resolved).as_posix()
        if rel not in ignored:
            found.append(rel)
    return found


def partition_test_files(
    files: Sequence[str],
    *,
    root: pathlib.Path,
) -> tuple[list[str], list[str]]:
    """Split ``files`` into ``(qt_files, non_qt_files)``, both sorted POSIX paths."""
    qt_files: list[str] = []
    non_qt_files: list[str] = []
    for rel in sorted(files):
        if classify_test_file_uses_qt(root / rel):
            qt_files.append(rel)
        else:
            non_qt_files.append(rel)
    return qt_files, non_qt_files


def load_duration_weights_from_ledger(ledger_path: pathlib.Path) -> dict[str, float]:
    """Aggregate per-file wall-clock durations (seconds) from a prior `pytest-ledger.jsonl`."""
    totals: dict[str, float] = {}
    info = read_ledger(ledger_path)
    for event in info["events"]:
        if event.get("event") != "report":
            continue
        nodeid = normalize_nodeid(str(event.get("nodeid", "")))
        if not nodeid:
            continue
        rel = nodeid.split("::", 1)[0]
        dur = event.get("duration")
        if isinstance(dur, (int, float)) and dur > 0:
            totals[rel] = totals.get(rel, 0.0) + float(dur)
    return {k: round(v, 4) for k, v in totals.items()}


def balance_non_qt_shards(
    non_qt_files: Sequence[str],
    workers: int,
    *,
    root: pathlib.Path | None = None,
    weights: Mapping[str, float] | None = None,
) -> list[list[str]]:
    """Deterministically LPT-balance ``non_qt_files`` across up to ``workers`` shards.

    Uses explicit ``weights`` (seconds) when given, otherwise measured duration weights in
    :data:`DEFAULT_SHARD_DURATION_WEIGHTS`, falling back to a unit-consistent file-size
    estimate (~20 KB/s, floor 0.05 s) so unmeasured files never dwarf real duration weights.
    """
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")
    if not non_qt_files:
        return []

    def _weight(rel: str) -> float:
        if weights is not None and rel in weights:
            return max(0.0, float(weights[rel]))
        if weights is None and rel in DEFAULT_SHARD_DURATION_WEIGHTS:
            return DEFAULT_SHARD_DURATION_WEIGHTS[rel]
        if root is not None:
            try:
                return max(0.05, float((root / rel).stat().st_size) / 20_000.0)
            except OSError:
                return 0.1
        return 1.0

    num_buckets = min(workers, len(non_qt_files))
    buckets: list[list[str]] = [[] for _ in range(num_buckets)]
    loads: list[float] = [0.0] * num_buckets

    weighted = sorted(
        ((rel, _weight(rel)) for rel in non_qt_files),
        key=lambda item: (-item[1], item[0]),
    )
    for rel, w in weighted:
        target = min(range(num_buckets), key=lambda idx: (loads[idx], len(buckets[idx]), idx))
        buckets[target].append(rel)
        loads[target] += w

    return [sorted(bucket) for bucket in buckets if bucket]


def plan_shards(
    root: pathlib.Path,
    *,
    workers: int,
    ignore: Sequence[str] = DEFAULT_IGNORE_TESTS,
    subset: Sequence[str] | None = None,
    weights: Mapping[str, float] | None = None,
) -> list[dict]:
    """Build the deterministic shard plan: 1 dedicated serial Qt shard + balanced non-Qt shards."""
    if workers < 1:
        raise ValueError(f"workers must be >= 1, got {workers}")
    files = discover_test_files(root, ignore=ignore, subset=subset)
    if not files:
        return [{"name": "all", "kind": "serial", "files": ["tests/"]}]
    if workers == 1:
        return [{"name": "all", "kind": "serial", "files": files}]

    qt_files, non_qt_files = partition_test_files(files, root=root)
    shards: list[dict] = []
    if qt_files:
        shards.append({"name": "qt", "kind": "qt", "files": qt_files})
    for idx, bucket in enumerate(
        balance_non_qt_shards(non_qt_files, workers, root=root, weights=weights)
    ):
        shards.append({"name": f"nonqt-{idx}", "kind": "nonqt", "files": bucket})
    return shards


def _extract_summary_red_lines(log_text: str) -> tuple[bool, list[str]]:
    """Return ``(summary_present, raw_red_lines)`` from the last summary section of ``log_text``."""
    lines = log_text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if _SUMMARY_HEADER.match(line.strip()):
            start = i + 1
    if start is None:
        return False, []
    red_lines: list[str] = []
    for line in lines[start:]:
        cleaned = line.rstrip("\r\n")
        if _RED_LINE.match(cleaned):
            red_lines.append(cleaned)
    return True, red_lines


def merge_shard_outputs(
    out: pathlib.Path,
    shard_results: Sequence[dict],
    *,
    wall_secs: float | None = None,
    workers: int | None = None,
    write_log: bool = True,
) -> dict:
    """Merge per-shard ledger, collected list, phase timings, and pytest log into ``out``.

    Preserves 100% compatibility with :func:`reconcile`: fail-closed on any missing,
    truncated, timed-out, or post-session-crashing shard, and appends a single canonical
    trailing ``short test summary info`` block combining all shards' ``FAILED``/``ERROR``
    summary lines so :func:`parse_log_reds` sees every shard's reds.
    """
    out.mkdir(parents=True, exist_ok=True)
    if not shard_results:
        raise ValueError("merge_shard_outputs requires at least one shard result")

    merged_events: list[dict] = [{
        "t": 0.0,
        "event": "session_start",
        "pid": os.getpid(),
        "parallel": True,
        "shards": [s["name"] for s in shard_results],
    }]
    collected_lines: list[str] = []
    log_sections: list[str] = []
    merged_red_lines: list[str] = []
    seen_red_lines: set[str] = set()
    any_summary = False

    merged_phases: dict[str, float] = {}
    shard_meta: dict[str, dict] = {}
    shard_exit_statuses: list[int] = []

    all_finished = True
    all_unconfigured = True
    any_collection_event = False
    ledger_collected_sum = 0
    timings_collected_sum = 0
    timings_completed_sum = 0
    timings_failed_sum = 0
    timings_error_sum = 0
    timings_collect_error_sum = 0
    timings_internal_error_sum = 0
    any_timings_missing = False
    crash_rc: int | None = None
    timeout_rc: int | None = None
    first_nonzero_rc: int | None = None
    max_shard_elapsed = 0.0

    completed_nodes: set[str] = set()
    failed_nodes: set[str] = set()
    errored_nodes: set[str] = set()
    collect_errors: set[str] = set()
    internal_error_count = 0
    watchdog_fired = False

    for spec in shard_results:
        name = spec["name"]
        kind = spec.get("kind", "nonqt")
        shard_dir = pathlib.Path(spec["dir"])
        shard_rc = int(spec["rc"])
        shard_files = list(spec.get("files", ()))

        if shard_rc in TIMEOUT_RCS and timeout_rc is None:
            timeout_rc = shard_rc
        if shard_rc != 0 and first_nonzero_rc is None:
            first_nonzero_rc = shard_rc

        shard_ledger = read_ledger(shard_dir / LEDGER)
        try:
            shard_timings = json.loads((shard_dir / TIMINGS).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            shard_timings = None
            any_timings_missing = True

        try:
            shard_log = (shard_dir / PYTEST_LOG).read_text(encoding="utf-8", errors="replace")
        except OSError:
            shard_log = ""

        try:
            shard_collected = [
                ln for ln in (shard_dir / COLLECTED).read_text(encoding="utf-8").splitlines()
                if ln
            ]
        except OSError:
            shard_collected = []
        collected_lines.extend(shard_collected)

        shard_collection_events = [
            e for e in shard_ledger["events"] if e.get("event") == "collection_finish"
        ]
        if shard_collection_events:
            any_collection_event = True
            count_val = shard_collection_events[-1].get("count")
            if isinstance(count_val, int):
                ledger_collected_sum += count_val

        shard_finish_events = [
            e for e in shard_ledger["events"] if e.get("event") == "session_finish"
        ]
        shard_sentinel = bool(shard_timings and shard_timings.get("session_finished") is True)
        shard_clean = (
            shard_ledger["present"]
            and not shard_ledger["truncated"]
            and bool(shard_finish_events)
            and shard_sentinel
        )
        if not shard_clean:
            all_finished = False
        if not (shard_timings and shard_timings.get("unconfigured") is True):
            all_unconfigured = False

        for event in shard_ledger["events"]:
            ev_name = event.get("event")
            annotated = {**event, "shard": name}
            if ev_name == "session_start":
                annotated["event"] = "shard_session_start"
            elif ev_name == "collection_finish":
                annotated["event"] = "shard_collection_finish"
            elif ev_name == "session_finish":
                annotated["event"] = "shard_session_finish"
            else:
                if ev_name == "watchdog_timeout":
                    watchdog_fired = True
                elif ev_name == "collect_error":
                    collect_errors.add(normalize_nodeid(event.get("nodeid", "")) or "<collection>")
                elif ev_name == "internal_error":
                    internal_error_count += 1
                elif ev_name == "report":
                    nodeid = normalize_nodeid(event.get("nodeid", ""))
                    if event.get("when") == "teardown":
                        completed_nodes.add(nodeid)
                    if event.get("outcome") == "failed":
                        (failed_nodes if event.get("when") == "call" else errored_nodes).add(nodeid)
            merged_events.append(annotated)

        if shard_timings is not None:
            for phase, secs in (shard_timings.get("phases_secs") or {}).items():
                if isinstance(secs, (int, float)):
                    merged_phases[phase] = merged_phases.get(phase, 0.0) + float(secs)
            timings_collected_sum += int(shard_timings.get("collected_count") or 0)
            timings_completed_sum += int(shard_timings.get("completed_node_count") or 0)
            timings_failed_sum += int(shard_timings.get("failed_count") or 0)
            timings_error_sum += int(shard_timings.get("error_count") or 0)
            timings_collect_error_sum += int(shard_timings.get("collect_error_count") or 0)
            timings_internal_error_sum += int(shard_timings.get("internal_error_count") or 0)
            shard_elapsed = float(shard_timings.get("elapsed_secs") or 0.0)
            max_shard_elapsed = max(max_shard_elapsed, shard_elapsed)
            s_exit = shard_timings.get("exit_status")
            if isinstance(s_exit, int):
                shard_exit_statuses.append(s_exit)
                if shard_sentinel and shard_rc not in TIMEOUT_RCS and shard_rc != s_exit:
                    if crash_rc is None:
                        crash_rc = shard_rc
        else:
            s_exit = None
            shard_elapsed = float(spec.get("elapsed_secs") or 0.0)
            max_shard_elapsed = max(max_shard_elapsed, shard_elapsed)

        shard_meta[name] = {
            "kind": kind,
            "files": len(shard_files),
            "rc": shard_rc,
            "exit_status": s_exit,
            "session_finished": shard_sentinel,
            "collected_count": (shard_timings or {}).get("collected_count"),
            "elapsed_secs": round(
                float(spec.get("elapsed_secs", shard_elapsed)), 4
            ),
            "phases_secs": (shard_timings or {}).get("phases_secs", {}),
        }

        has_summary, raw_red_lines = _extract_summary_red_lines(shard_log)
        if has_summary:
            any_summary = True
        for line in raw_red_lines:
            if line not in seen_red_lines:
                seen_red_lines.add(line)
                merged_red_lines.append(line)

        section_body = shard_log
        if section_body and not section_body.endswith("\n"):
            section_body += "\n"
        log_sections.append(
            f"=== shard {name} ({kind}, {len(shard_files)} files, rc={shard_rc}) ===\n"
            f"{section_body}"
        )

    total_collected = ledger_collected_sum if any_collection_event else 0
    if any_collection_event:
        merged_events.append({
            "t": round(wall_secs if wall_secs is not None else max_shard_elapsed, 4),
            "event": "collection_finish",
            "count": total_collected,
        })

    merged_exit_status: int | None
    if all_finished:
        if 3 in shard_exit_statuses or internal_error_count:
            merged_exit_status = 3
        elif 4 in shard_exit_statuses:
            merged_exit_status = 4
        elif 2 in shard_exit_statuses or collect_errors:
            merged_exit_status = 2
        elif 1 in shard_exit_statuses or failed_nodes or errored_nodes:
            merged_exit_status = 1
        elif total_collected == 0 and 5 in shard_exit_statuses:
            merged_exit_status = 5
        elif total_collected > 0 and all(code in (0, 5) for code in shard_exit_statuses):
            merged_exit_status = 0
        else:
            nonzero = [code for code in shard_exit_statuses if code != 0]
            merged_exit_status = nonzero[0] if nonzero else 0
    else:
        merged_exit_status = None

    if timeout_rc is not None or watchdog_fired:
        merged_rc = timeout_rc if timeout_rc is not None else WATCHDOG_RC
    elif crash_rc is not None:
        merged_rc = crash_rc
    elif not all_finished:
        merged_rc = first_nonzero_rc if first_nonzero_rc is not None else 1
    else:
        merged_rc = merged_exit_status if merged_exit_status is not None else 0

    if all_finished:
        merged_events.append({
            "t": round(wall_secs if wall_secs is not None else max_shard_elapsed, 4),
            "event": "session_finish",
            "exit_status": merged_exit_status,
            "collected_count": total_collected,
            "completed_node_count": len(completed_nodes),
            "failed_count": len(failed_nodes),
            "error_count": len(errored_nodes),
            "shards": len(shard_results),
        })

    ledger_tmp = (out / LEDGER).with_name(LEDGER + ".tmp")
    ledger_tmp.write_text(
        "".join(json.dumps(ev, sort_keys=True) + "\n" for ev in merged_events),
        encoding="utf-8",
        newline="\n",
    )
    os.replace(ledger_tmp, out / LEDGER)

    (out / COLLECTED).write_text(
        "".join(n + "\n" for n in collected_lines),
        encoding="utf-8",
        newline="\n",
    )

    elapsed_val = round(wall_secs if wall_secs is not None else max_shard_elapsed, 4)
    timings_data = {
        "phases_secs": {k: round(v, 4) for k, v in sorted(merged_phases.items())},
        "session_finished": all_finished,
        "unconfigured": all_unconfigured,
        "collected_count": total_collected if any_timings_missing else timings_collected_sum,
        "completed_node_count": (
            len(completed_nodes) if any_timings_missing else timings_completed_sum
        ),
        "failed_count": len(failed_nodes) if any_timings_missing else timings_failed_sum,
        "error_count": len(errored_nodes) if any_timings_missing else timings_error_sum,
        "collect_error_count": (
            len(collect_errors) if any_timings_missing else timings_collect_error_sum
        ),
        "internal_error_count": (
            internal_error_count if any_timings_missing else timings_internal_error_sum
        ),
        "exit_status": merged_exit_status,
        "pid": os.getpid(),
        "elapsed_secs": elapsed_val,
        "parallel": True,
        "workers": workers if workers is not None else len(shard_results),
        "shards": shard_meta,
    }
    _write_json_atomic(out / TIMINGS, timings_data)

    merged_log = "\n".join(log_sections)
    if any_summary or merged_red_lines:
        if merged_log and not merged_log.endswith("\n"):
            merged_log += "\n"
        merged_log += "=========================== short test summary info ===========================\n"
        for line in sorted(merged_red_lines):
            merged_log += line + "\n"
    if write_log:
        (out / PYTEST_LOG).write_text(merged_log, encoding="utf-8", newline="\n")

    return {
        "rc": merged_rc,
        "exit_status": merged_exit_status,
        "session_finished": all_finished,
        "collected_count": total_collected,
        "completed_node_count": len(completed_nodes),
        "failed_count": len(failed_nodes),
        "error_count": len(errored_nodes),
        "merged_log": merged_log,
        "timings": timings_data,
    }


def run_parallel_shards(
    out: pathlib.Path,
    worktree: pathlib.Path,
    here_dir: pathlib.Path,
    workers_raw: str | int,
    *,
    pytest_cap: int | None = None,
    subset: Sequence[str] | None = None,
    log_to_stdout: bool = False,
) -> dict:
    """Partition tests into 1 serial Qt shard + ``N`` parallel non-Qt shards, run, and merge."""
    workers = resolve_worker_count(workers_raw)
    out.mkdir(parents=True, exist_ok=True)
    shards_root = out / SHARDS_DIR
    shards_root.mkdir(parents=True, exist_ok=True)

    plan = plan_shards(worktree, workers=workers, subset=subset)
    _write_json_atomic(shards_root / SHARD_PLAN, {
        "worktree": str(worktree),
        "workers": workers,
        "shards": plan,
    })

    deadline_env = os.environ.get("BATCH_GATE_DEADLINE_EPOCH")
    if deadline_env:
        deadline_epoch: float | None = float(deadline_env)
    elif pytest_cap is not None:
        deadline_epoch = time.time() + float(pytest_cap)
    else:
        deadline_epoch = None

    pid_lock = threading.Lock()
    active_pids: dict[str, int] = {}

    def _record_pid(shard_name: str, pid: int) -> None:
        with pid_lock:
            active_pids[shard_name] = pid
            _write_json_atomic(shards_root / SHARD_PIDS, dict(active_pids))

    t0 = time.perf_counter()

    def _run_one(shard: dict) -> dict:
        shard_name = shard["name"]
        shard_dir = shards_root / shard_name
        shard_dir.mkdir(parents=True, exist_ok=True)
        files_path = shard_dir / "files.txt"
        files_path.write_text(
            "".join(f + "\n" for f in shard["files"]),
            encoding="utf-8",
            newline="\n",
        )

        shard_env = os.environ.copy()
        shard_env["BATCH_GATE_OUT"] = str(shard_dir)
        if deadline_epoch is not None:
            shard_env["BATCH_GATE_DEADLINE_EPOCH"] = str(deadline_epoch)

        runner_code = (
            "import pathlib, sys, pytest; "
            "sys.path.insert(0, sys.argv[1]); "
            "targets = [ln for ln in pathlib.Path(sys.argv[2]).read_text("
            "encoding='utf-8').splitlines() if ln]; "
            "raise SystemExit(pytest.main(sys.argv[3:] + targets))"
        )
        cmd = [
            sys.executable,
            "-c",
            runner_code,
            str(here_dir),
            str(files_path),
            "-q",
            "-rfE",
            "-p",
            "no:cacheprovider",
            "-p",
            "batch_gate_report",
            "--ignore=tests/test_launch_provenance.py",
        ]

        st0 = time.perf_counter()
        log_path = shard_dir / PYTEST_LOG
        # Give each concurrent shard its own `--basetemp` (without changing `%TEMP%`, which
        # tests such as `test_interlaunch.py` inspect directly) so parallel shards cannot
        # race in pytest's shared `pytest-of-<user>` cleanup on Windows.
        with tempfile.TemporaryDirectory(
            prefix=f"pf-{shard_name}-", ignore_cleanup_errors=True
        ) as shard_tmp:
            basetemp = str(pathlib.Path(shard_tmp) / "bt")
            shard_cmd = [
                *cmd[:-1],
                f"--basetemp={basetemp}",
                cmd[-1],
            ]
            with log_path.open("wb") as log_fh:
                proc = subprocess.Popen(
                    shard_cmd,
                    cwd=str(worktree),
                    env=shard_env,
                    stdout=log_fh,
                    stderr=subprocess.STDOUT,
                )
                _record_pid(shard_name, proc.pid)
                if deadline_epoch is not None:
                    wait_secs = max(0.5, (deadline_epoch + 2.0) - time.time())
                    try:
                        rc = proc.wait(timeout=wait_secs)
                    except subprocess.TimeoutExpired:
                        _kill_pid_tree(proc.pid)
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            pass
                        rc = WATCHDOG_RC
                else:
                    rc = proc.wait()

        return {
            "name": shard_name,
            "kind": shard["kind"],
            "dir": shard_dir,
            "rc": rc,
            "files": shard["files"],
            "elapsed_secs": round(time.perf_counter() - st0, 4),
        }

    # Run the dedicated serial Qt shard concurrently alongside the N parallel non-Qt shards.
    max_pool = min(len(plan), workers + 1)
    with ThreadPoolExecutor(max_workers=max(1, max_pool)) as pool:
        results = list(pool.map(_run_one, plan))

    wall_secs = time.perf_counter() - t0
    merged = merge_shard_outputs(
        out,
        results,
        wall_secs=wall_secs,
        workers=workers,
        write_log=not log_to_stdout,
    )
    if log_to_stdout:
        sys.stdout.buffer.write(merged["merged_log"].encode("utf-8"))
        sys.stdout.buffer.flush()
    return merged


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--reconcile", metavar="OUT", type=pathlib.Path)
    mode.add_argument("--kill-orphan", metavar="OUT", type=pathlib.Path)
    mode.add_argument("--run-shards", metavar="OUT", type=pathlib.Path)
    mode.add_argument("--plan-shards", metavar="WORKTREE", type=pathlib.Path)
    parser.add_argument("--known-red", action="append", default=[], type=pathlib.Path)
    parser.add_argument("--pytest-cap", type=int, default=None)
    parser.add_argument("--worktree", type=pathlib.Path, default=None)
    parser.add_argument("--here-dir", type=pathlib.Path, default=None)
    parser.add_argument("--workers", default="1")
    parser.add_argument("--subset", action="append", default=[])
    parser.add_argument("--log-to-stdout", action="store_true", default=False)
    args = parser.parse_args(argv)
    if args.kill_orphan is not None:
        print(kill_orphan(args.kill_orphan))
        return 0
    if args.plan_shards is not None:
        workers = resolve_worker_count(args.workers)
        plan = plan_shards(
            args.plan_shards,
            workers=workers,
            subset=args.subset or None,
        )
        print(json.dumps({"workers": workers, "shards": plan}, indent=2))
        return 0
    if args.run_shards is not None:
        worktree = args.worktree or pathlib.Path.cwd()
        here_dir = args.here_dir or pathlib.Path(__file__).resolve().parent
        merged = run_parallel_shards(
            args.run_shards,
            worktree,
            here_dir,
            args.workers,
            pytest_cap=args.pytest_cap,
            subset=args.subset or None,
            log_to_stdout=args.log_to_stdout,
        )
        return int(merged["rc"])
    gate = reconcile(args.reconcile, args.known_red, pytest_cap=args.pytest_cap)
    print("\n".join(summary_lines(gate)))
    return gate["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
