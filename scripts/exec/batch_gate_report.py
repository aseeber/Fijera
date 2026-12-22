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
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import time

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


def kill_orphan(out: pathlib.Path) -> str:
    ledger = read_ledger(out / LEDGER)
    pids = [e.get("pid") for e in ledger["events"] if e.get("event") == "session_start"]
    if not pids or not isinstance(pids[0], int):
        return "no pid in ledger"
    pid = pids[0]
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--reconcile", metavar="OUT", type=pathlib.Path)
    mode.add_argument("--kill-orphan", metavar="OUT", type=pathlib.Path)
    parser.add_argument("--known-red", action="append", default=[], type=pathlib.Path)
    parser.add_argument("--pytest-cap", type=int, default=None)
    args = parser.parse_args(argv)
    if args.kill_orphan is not None:
        print(kill_orphan(args.kill_orphan))
        return 0
    gate = reconcile(args.reconcile, args.known_red, pytest_cap=args.pytest_cap)
    print("\n".join(summary_lines(gate)))
    return gate["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
