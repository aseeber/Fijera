"""Wave 3 Track 4 tests: parallel Tier-2 batch-gate sharding, markers, and `tests/_helpers.py`.

Covers:
  1. Pytest category marker registration in `tests/conftest.py` (`requires_ij1src`,
     `requires_fiji`, `tools`, `qt`, alongside `slow` and `fiji_live`) under
     `--strict-markers -W error` with zero impact on `--tier1`.
  2. Zero-Qt shared helpers in `tests/_helpers.py` (`read_reference_tsv`,
     `read_java_lines`, `worktree_subprocess_env`, `classify_test_file_uses_qt`).
  3. Static Qt vs non-Qt test file classification (AST-based, zero false positives on
     zero-Qt suites asserting `"PySide6" not in sys.modules`), parity between
     `tests._helpers` and `batch_gate_report` across all `tests/test_*.py` files.
  4. Worker resolution, test discovery, LPT non-Qt shard balancing, and shard planning
     (1 dedicated serial Qt shard + up to `N` balanced non-Qt shards).
  5. Fail-closed merging of `pytest-ledger.jsonl`, `pytest-collected.txt`,
     `pytest-phase-timings.json`, and `pytest.log`, plus `--reconcile` parity with
     serial output across passing, known-red, unexpected-red, empty, collection-error,
     truncated-ledger, post-session-crash, and timeout scenarios.
  6. End-to-end `scripts/exec/batch-gate` runs comparing `BATCH_GATE_WORKERS=1`,
     `BATCH_GATE_WORKERS=3`, and `BATCH_GATE_WORKERS=auto` in an isolated stub repo.
"""
from __future__ import annotations

import contextlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import textwrap

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
EXEC = REPO / "scripts" / "exec"
BATCH_GATE = EXEC / "batch-gate"
REPORT = EXEC / "batch_gate_report.py"
PY_WRAPPER = EXEC / "py"
HELPERS_PATH = REPO / "tests" / "_helpers.py"
GIT_BASH = pathlib.Path(r"C:\Program Files\Git\bin\bash.exe")
VENV = pathlib.Path(sys.prefix)

sys.path.insert(0, str(EXEC))
sys.path.insert(0, str(REPO / "tests"))
import _helpers as test_helpers
import batch_gate_report as bgr

PHASES = (
    "collection",
    "test_execution",
    "terminal_reporting",
    "sessionfinish",
    "session_teardown",
)


def _bash_exe() -> str | None:
    if GIT_BASH.exists():
        return str(GIT_BASH)
    return shutil.which("bash")


BASH = _bash_exe()

needs_gate_env = pytest.mark.skipif(
    os.name != "nt"
    or BASH is None
    or sys.prefix == sys.base_prefix
    or not (VENV / "Scripts" / "python.exe").is_file(),
    reason="end-to-end batch-gate tests run under Git Bash against the project venv on Windows",
)


# --------------------------------------------------------------------------------------
# 1. File hygiene (LF-only) and syntax checks.
# --------------------------------------------------------------------------------------

@pytest.mark.parametrize(
    "path",
    [BATCH_GATE, REPORT, HELPERS_PATH, pathlib.Path(__file__)],
    ids=lambda p: p.name,
)
def test_track4_files_use_lf_only(path: pathlib.Path) -> None:
    raw = path.read_bytes()
    assert b"\r\n" not in raw, f"{path.name} must use LF line endings"
    assert b"\r" not in raw, f"{path.name} contains a stray CR byte"


def test_batch_gate_parallel_flags_and_bash_syntax(tmp_path: pathlib.Path) -> None:
    if BASH is None:
        pytest.skip("bash not available on PATH")
    proc = subprocess.run(
        [BASH, "-n", str(BATCH_GATE)],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    text = BATCH_GATE.read_text(encoding="utf-8")
    assert "BATCH_GATE_WORKERS" in text
    assert "--run-shards" in text
    assert "--reconcile" in text


# --------------------------------------------------------------------------------------
# 2. Pytest category markers registered in `tests/conftest.py`.
# --------------------------------------------------------------------------------------

def test_conftest_registers_all_category_markers(pytestconfig) -> None:
    registered = {
        line.split(":", 1)[0].strip()
        for line in pytestconfig.getini("markers")
        if line.strip()
    }
    expected = {"slow", "fiji_live", "requires_ij1src", "requires_fiji", "tools", "qt"}
    assert expected <= registered, f"missing markers: {expected - registered}"


def test_category_markers_pass_strict_markers_and_w_error_in_subprocess(
    tmp_path: pathlib.Path,
) -> None:
    """New category markers are accepted under `pyproject.toml` `--strict-markers -W error`."""
    probe = tmp_path / "test_marker_probe.py"
    probe.write_text(
        textwrap.dedent(
            """\
            import pytest

            @pytest.mark.requires_ij1src
            def test_ij1src():
                assert True

            @pytest.mark.requires_fiji
            def test_fiji():
                assert True

            @pytest.mark.tools
            def test_tools():
                assert True

            @pytest.mark.qt
            def test_qt():
                assert True

            @pytest.mark.slow
            def test_slow():
                assert True
            """
        ),
        encoding="utf-8",
        newline="\n",
    )
    sub_tmp = tmp_path / "_tmp"
    sub_tmp.mkdir()
    basetemp = tmp_path / "_bt"
    # Copy `pyproject.toml` beside `probe` so `-c` and `--rootdir` share the same
    # drive/directory (on Windows, a cross-drive `-c F:\...\pyproject.toml` with
    # `probe` on `C:\...\Temp` causes pytest to scan the shared temp directory).
    local_cfg = tmp_path / "pyproject.toml"
    shutil.copy2(REPO / "pyproject.toml", local_cfg)
    env = test_helpers.worktree_subprocess_env(
        {"TEMP": str(sub_tmp), "TMP": str(sub_tmp), "TMPDIR": str(sub_tmp)}
    )
    runner = (
        "import pathlib, sys, pytest; "
        "root = pathlib.Path(sys.argv[1]); "
        "sys.path.insert(0, str(root / 'tests')); "
        "raise SystemExit(pytest.main(["
        "'-q', '-p', 'no:cacheprovider', '-c', sys.argv[5], "
        "'--rootdir', sys.argv[3], '--basetemp', sys.argv[4], "
        "'--strict-markers', '-W', 'error', '-p', 'conftest', '--noconftest', "
        "sys.argv[2]]))"
    )
    proc = subprocess.run(
        [
            sys.executable, "-c", runner,
            str(REPO), str(probe), str(tmp_path), str(basetemp), str(local_cfg),
        ],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "5 passed" in proc.stdout

    # Also verify `-m` marker selection works cleanly under `--strict-markers`
    runner_select = runner.replace(
        "sys.argv[2]]",
        "'-m', 'requires_ij1src or tools', sys.argv[2]]",
    )
    basetemp_sel = tmp_path / "_bt_sel"
    proc_sel = subprocess.run(
        [
            sys.executable, "-c", runner_select,
            str(REPO), str(probe), str(tmp_path), str(basetemp_sel), str(local_cfg),
        ],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc_sel.returncode == 0, proc_sel.stdout + proc_sel.stderr
    assert "2 passed" in proc_sel.stdout and "3 deselected" in proc_sel.stdout


def test_conftest_marker_filtering_and_tier1_unaffected(pytestconfig) -> None:
    """`conftest.pytest_configure` registers markers via `addinivalue_line` and keeps `--tier1` intact."""
    conftest_path = (REPO / "tests" / "conftest.py").resolve()
    conftest = next(
        plugin
        for plugin in pytestconfig.pluginmanager.get_plugins()
        if getattr(plugin, "__file__", None)
        and pathlib.Path(plugin.__file__).resolve() == conftest_path
    )

    recorded: list[tuple[str, str]] = []

    class _FakeConfig:
        def addinivalue_line(self, name: str, line: str) -> None:
            recorded.append((name, line))

    conftest.pytest_configure(_FakeConfig())
    names = {line.split(":", 1)[0].strip() for key, line in recorded if key == "markers"}
    assert names == {"slow", "fiji_live", "requires_ij1src", "requires_fiji", "tools", "qt"}
    assert len(conftest.tier1_files()) >= 400


# --------------------------------------------------------------------------------------
# 3. `tests/_helpers.py` contracts (zero-Qt, TSV, Java lines, subprocess env).
# --------------------------------------------------------------------------------------

def test_helpers_module_imports_zero_qt_and_zero_pytest() -> None:
    """`tests/_helpers.py` is pure stdlib: importing it never loads PySide6, ui, or pytest."""
    env = test_helpers.worktree_subprocess_env()
    probe = (
        "import pathlib, sys; "
        f"sys.path.insert(0, {str(REPO / 'tests')!r}); "
        "import _helpers; "
        "bad = [m for m in sys.modules if m == 'pytest' or m.startswith(('PySide6', 'shiboken6', 'pyfiji.ui'))]; "
        "assert not bad, f'unexpected imports: {bad}'; "
        "assert set(_helpers.__all__) >= {'read_reference_tsv', 'read_java_lines', "
        "'worktree_subprocess_env', 'classify_test_file_uses_qt'}"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_read_reference_tsv_reads_committed_and_synthetic_files(tmp_path: pathlib.Path) -> None:
    rows = test_helpers.read_reference_tsv("open-samples-menu.tsv")
    assert len(rows) > 10
    assert {"kind", "label"} <= set(rows[0].keys())

    # Synthetic TSV containing literal quotes (preserved under QUOTE_NONE default)
    custom = tmp_path / "quoted.tsv"
    custom.write_text(
        'col_a\tcol_b\n"quoted"\tplain\nfoo\tbar "baz"\n',
        encoding="utf-8",
        newline="\n",
    )
    parsed_abs = test_helpers.read_reference_tsv(custom)
    assert parsed_abs == [
        {"col_a": '"quoted"', "col_b": "plain"},
        {"col_a": "foo", "col_b": 'bar "baz"'},
    ]
    parsed_dir = test_helpers.read_reference_tsv("quoted.tsv", wayfinder_dir=tmp_path)
    assert parsed_dir == parsed_abs

    with pytest.raises(FileNotFoundError, match="Reference TSV not found"):
        test_helpers.read_reference_tsv("does-not-exist-wave3.tsv", wayfinder_dir=tmp_path)


def test_read_java_lines_slices_1_indexed_inclusive_and_validates(tmp_path: pathlib.Path) -> None:
    java = tmp_path / "ij" / "Demo.java"
    java.parent.mkdir(parents=True)
    java.write_text(
        "line1\nline2\nline3\nline4\nline5\n",
        encoding="utf-8",
        newline="\n",
    )
    assert test_helpers.read_java_lines("ij/Demo.java", ij1_root=tmp_path) == [
        "line1",
        "line2",
        "line3",
        "line4",
        "line5",
    ]
    assert test_helpers.read_java_lines("ij/Demo.java", 2, 4, ij1_root=tmp_path) == [
        "line2",
        "line3",
        "line4",
    ]
    assert test_helpers.read_java_lines("ij/Demo.java", 4, ij1_root=tmp_path) == [
        "line4",
        "line5",
    ]
    assert test_helpers.read_java_lines(java, 3, 3) == ["line3"]

    with pytest.raises(ValueError, match="start line must be >= 1"):
        test_helpers.read_java_lines("ij/Demo.java", 0, 2, ij1_root=tmp_path)
    with pytest.raises(ValueError, match="end line"):
        test_helpers.read_java_lines("ij/Demo.java", 4, 2, ij1_root=tmp_path)
    with pytest.raises(FileNotFoundError, match=r"ImageJ 1\.54p Java source not found"):
        test_helpers.read_java_lines("ij/Missing.java", ij1_root=tmp_path)


def test_worktree_subprocess_env_pins_src_offscreen_and_drops_pythonutf8(
    tmp_path: pathlib.Path,
) -> None:
    base = {"PATH": "/bin", "PYTHONPATH": "/wrong/src", "PYTHONUTF8": "1", "KEEP": "yes"}
    env = test_helpers.worktree_subprocess_env(
        {"EXTRA_FLAG": "42"},
        repo_root=tmp_path,
        inherit=base,
    )
    assert env["PYTHONPATH"] == str(tmp_path / "src")
    assert env["QT_QPA_PLATFORM"] == "offscreen"
    assert "PYTHONUTF8" not in env
    assert env["KEEP"] == "yes"
    assert env["EXTRA_FLAG"] == "42"
    # Does not mutate input dict
    assert base["PYTHONPATH"] == "/wrong/src" and base["PYTHONUTF8"] == "1"

    env_keep = test_helpers.worktree_subprocess_env(
        offscreen=False,
        drop_pythonutf8=False,
        repo_root=tmp_path,
        inherit=base,
    )
    assert "QT_QPA_PLATFORM" not in env_keep
    assert env_keep["PYTHONUTF8"] == "1"

    # Real subprocess launched with default worktree_subprocess_env resolves this worktree's src/
    live_env = test_helpers.worktree_subprocess_env()
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import pathlib, pyfiji; print(pathlib.Path(pyfiji.__file__).resolve())",
        ],
        cwd=str(REPO),
        env=live_env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    resolved = pathlib.Path(proc.stdout.strip()).resolve()
    assert resolved.is_relative_to((REPO / "src").resolve()), resolved


# --------------------------------------------------------------------------------------
# 4. Qt vs non-Qt test file classification (synthetic + full-repo parity).
# --------------------------------------------------------------------------------------

@pytest.mark.parametrize(
    "snippet",
    [
        "import PySide6\n",
        "from PySide6.QtWidgets import QApplication\n",
        "import shiboken6\n",
        "from pyfiji.ui.theme import ThemeSpec\n",
        "from pyfiji import ui\n",
        "import fiji_rows\n",
        "from tests import fiji_rows\n",
        "import clipboard_fidelity\n",
        "from tools import menupopup\n",
        "import pytest\npytest.importorskip('PySide6')\n",
        "import importlib\nimportlib.import_module('pyfiji.ui.main_window')\n",
        "__import__('PySide6.QtCore')\n",
        "def test_win(app):\n    assert app is not None\n",
        "def test_font(real_fonts):\n    assert real_fonts\n",
        "import pytest\n@pytest.fixture\ndef fx(qtbot):\n    return qtbot\n",
        "import pytest\n@pytest.mark.usefixtures('app')\ndef test_x():\n    pass\n",
        "import pytest\n@pytest.mark.qt\ndef test_marked():\n    pass\n",
        "import pytest\npytestmark = pytest.mark.qt\ndef test_mod():\n    pass\n",
        "import command_survey as cs\ndef test_rows():\n    cs.pyfiji_rows()\n",
        "import command_survey as cs\ndef test_live():\n    cs.live_refusals()\n",
        "def test_drain(x):\n    x._flush_leaked_qt_widgets()\n",
        "def syntax_error(:\n",
    ],
)
def test_classify_qt_positive_controls(snippet: str) -> None:
    assert test_helpers.classify_test_file_uses_qt(source=snippet) is True
    assert bgr.classify_test_file_uses_qt(source=snippet) is True


@pytest.mark.parametrize(
    "snippet",
    [
        "import numpy as np\ndef test_math():\n    assert np.zeros(2).sum() == 0\n",
        (
            "import sys\n"
            "def test_zero_qt():\n"
            "    assert 'PySide6' not in sys.modules\n"
            "    assert 'pyfiji.ui' not in sys.modules\n"
        ),
        '"""Docstring mentioning MainWindow, QApplication, and PySide6."""\n'
        "def test_doc():\n    assert True\n",
        "import command_survey as cs\ndef test_pre(tmp_path):\n    cs.precondition('a', tmp_path)\n",
        "def helper(app):\n    return app\ndef test_plain():\n    assert helper(1) == 1\n",
    ],
)
def test_classify_qt_negative_controls(snippet: str) -> None:
    assert test_helpers.classify_test_file_uses_qt(source=snippet) is False
    assert bgr.classify_test_file_uses_qt(source=snippet) is False


def test_classify_qt_spot_checks() -> None:
    """`tests._helpers` and `batch_gate_report` agree on real Qt and zero-Qt suites."""
    for qt_name in (
        "test_conftest_qt_cleanup.py",
        "test_menu_geometry.py",
        "test_qt_origins.py",
        "test_roi_defaults.py",
        "test_crossplat_ci.py",
        "test_analyze_tools_rows.py",
    ):
        path = REPO / "tests" / qt_name
        assert bgr.classify_test_file_uses_qt(path) is True, qt_name
        assert test_helpers.classify_test_file_uses_qt(path) is True, qt_name

    for non_qt_name in (
        "test_api.py",
        "test_api_docs_coverage.py",
        "test_wave1_api_formats.py",
        "test_surface_plotter.py",
        "test_wave3_arch_ci.py",
    ):
        path = REPO / "tests" / non_qt_name
        assert bgr.classify_test_file_uses_qt(path) is False, non_qt_name
        assert test_helpers.classify_test_file_uses_qt(path) is False, non_qt_name


@pytest.mark.slow
def test_classify_qt_parity_across_entire_repo() -> None:
    """`tests._helpers` and `batch_gate_report` agree on every `tests/test_*.py` file."""
    test_files = sorted((REPO / "tests").glob("test_*.py"))
    assert test_files
    mismatches = [
        p.name
        for p in test_files
        if test_helpers.classify_test_file_uses_qt(p) != bgr.classify_test_file_uses_qt(p)
    ]
    assert mismatches == [], f"classifier mismatch on: {mismatches}"


# --------------------------------------------------------------------------------------
# 5. Worker resolution, shard balancing, and shard planning.
# --------------------------------------------------------------------------------------

def test_resolve_worker_count() -> None:
    assert bgr.resolve_worker_count(None) == 1
    assert bgr.resolve_worker_count("") == 1
    assert bgr.resolve_worker_count("1") == 1
    assert bgr.resolve_worker_count(1) == 1
    assert bgr.resolve_worker_count("4") == 4
    assert bgr.resolve_worker_count(6) == 6
    assert bgr.resolve_worker_count("auto", cpu_count=1) == 1
    assert bgr.resolve_worker_count("auto", cpu_count=2) == 2
    assert bgr.resolve_worker_count("AUTO", cpu_count=4) == 4
    assert bgr.resolve_worker_count("auto", cpu_count=24) == bgr.DEFAULT_AUTO_WORKERS_CAP

    for bad in ("0", "-3", "nope", 0, -1, True):
        with pytest.raises(ValueError):
            bgr.resolve_worker_count(bad)


def test_balance_non_qt_shards_lpt_deterministic_and_balanced() -> None:
    weights = {
        "tests/test_a.py": 100.0,
        "tests/test_b.py": 90.0,
        "tests/test_c.py": 40.0,
        "tests/test_d.py": 35.0,
        "tests/test_e.py": 30.0,
        "tests/test_f.py": 25.0,
        "tests/test_g.py": 20.0,
        "tests/test_h.py": 10.0,
    }
    shards = bgr.balance_non_qt_shards(list(weights), workers=4, weights=weights)
    assert len(shards) == 4
    flat = [f for bucket in shards for f in bucket]
    assert sorted(flat) == sorted(weights)
    assert len(flat) == len(set(flat))
    # Every shard sorted alphabetically internally
    assert all(bucket == sorted(bucket) for bucket in shards)
    # LPT balance: total=350, ideal=87.5; max load must stay <= 105
    loads = [sum(weights[f] for f in bucket) for bucket in shards]
    assert max(loads) <= 105.0 and min(loads) >= 65.0, loads

    # Deterministic on repeated calls regardless of input order
    shards2 = bgr.balance_non_qt_shards(list(reversed(weights)), workers=4, weights=weights)
    assert shards2 == shards

    # Fewer files than workers creates only len(files) shards
    small = bgr.balance_non_qt_shards(["tests/test_x.py", "tests/test_y.py"], workers=4)
    assert len(small) == 2
    assert bgr.balance_non_qt_shards([], workers=4) == []
    with pytest.raises(ValueError):
        bgr.balance_non_qt_shards(["tests/test_x.py"], workers=0)


def test_plan_shards_partitions_qt_and_non_qt(tmp_path: pathlib.Path) -> None:
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_qt1.py").write_text("from PySide6 import QtCore\ndef test_q(): pass\n", encoding="utf-8")
    (tests_dir / "test_qt2.py").write_text("import pytest\n@pytest.mark.qt\ndef test_q2(): pass\n", encoding="utf-8")
    for idx in range(5):
        (tests_dir / f"test_cpu_{idx}.py").write_text(
            f"def test_c():\n    assert {idx} == {idx}\n" + ("# pad\n" * (idx + 1) * 5),
            encoding="utf-8",
        )
    # Explicitly ignored file
    (tests_dir / "test_ignored.py").write_text("def test_ignored(): pass\n", encoding="utf-8")

    plan = bgr.plan_shards(tmp_path, workers=3, ignore=("tests/test_ignored.py",))
    assert [s["name"] for s in plan] == ["qt", "nonqt-0", "nonqt-1", "nonqt-2"]
    assert plan[0]["kind"] == "qt"
    assert plan[0]["files"] == ["tests/test_qt1.py", "tests/test_qt2.py"]
    nonqt_all = sorted(f for s in plan[1:] for f in s["files"])
    assert nonqt_all == [f"tests/test_cpu_{i}.py" for i in range(5)]
    assert "tests/test_ignored.py" not in nonqt_all

    # workers=1 -> single serial shard
    serial_plan = bgr.plan_shards(tmp_path, workers=1, ignore=("tests/test_ignored.py",))
    assert len(serial_plan) == 1 and serial_plan[0]["kind"] == "serial"
    assert len(serial_plan[0]["files"]) == 7

    # Empty tests/ directory -> fallback single shard targeting tests/
    empty_root = tmp_path / "empty_repo"
    (empty_root / "tests").mkdir(parents=True)
    assert bgr.plan_shards(empty_root, workers=4) == [
        {"name": "all", "kind": "serial", "files": ["tests/"]}
    ]


# --------------------------------------------------------------------------------------
# 6. Synthetic ledger/timings/log merging + `--reconcile` fail-closed contract tests.
# --------------------------------------------------------------------------------------

def _write_fake_shard(
    shard_dir: pathlib.Path,
    *,
    collected: list[str],
    passed: list[str] = (),
    failed: list[str] = (),
    setup_errors: list[str] = (),
    teardown_errors: list[str] = (),
    collect_errors: list[str] = (),
    exit_status: int | None = 0,
    session_finished: bool = True,
    unconfigured: bool = True,
    watchdog: bool = False,
    truncate_ledger: bool = False,
    phases: dict[str, float] | None = None,
    log_extra: str = "",
) -> None:
    shard_dir.mkdir(parents=True, exist_ok=True)
    events: list[dict] = [
        {"t": 0.0, "event": "session_start", "pid": 999999, "argv": ["pytest"]},
        {"t": 0.1, "event": "collection_finish", "count": len(collected)},
    ]
    for ce in collect_errors:
        events.append({"t": 0.11, "event": "collect_error", "nodeid": ce, "longrepr": "SyntaxError"})
    completed = set()
    for node in passed:
        events.append({"t": 0.2, "event": "report", "nodeid": node, "when": "setup", "outcome": "passed", "duration": 0.01})
        events.append({"t": 0.21, "event": "report", "nodeid": node, "when": "call", "outcome": "passed", "duration": 0.01})
        events.append({"t": 0.22, "event": "report", "nodeid": node, "when": "teardown", "outcome": "passed", "duration": 0.01})
        completed.add(node)
    for node in failed:
        events.append({"t": 0.3, "event": "report", "nodeid": node, "when": "setup", "outcome": "passed", "duration": 0.01})
        events.append({"t": 0.31, "event": "report", "nodeid": node, "when": "call", "outcome": "failed", "duration": 0.01, "longrepr": "AssertionError"})
        events.append({"t": 0.32, "event": "report", "nodeid": node, "when": "teardown", "outcome": "passed", "duration": 0.01})
        completed.add(node)
    for node in setup_errors:
        events.append({"t": 0.4, "event": "report", "nodeid": node, "when": "setup", "outcome": "failed", "duration": 0.01, "longrepr": "RuntimeError"})
        events.append({"t": 0.41, "event": "report", "nodeid": node, "when": "teardown", "outcome": "passed", "duration": 0.01})
        completed.add(node)
    for node in teardown_errors:
        events.append({"t": 0.5, "event": "report", "nodeid": node, "when": "setup", "outcome": "passed", "duration": 0.01})
        events.append({"t": 0.51, "event": "report", "nodeid": node, "when": "call", "outcome": "passed", "duration": 0.01})
        events.append({"t": 0.52, "event": "report", "nodeid": node, "when": "teardown", "outcome": "failed", "duration": 0.01, "longrepr": "RuntimeError"})
        completed.add(node)
    if watchdog:
        events.append({"t": 5.0, "event": "watchdog_timeout", "deadline_epoch": 1.0})
    if session_finished:
        events.append({
            "t": 0.6,
            "event": "session_finish",
            "exit_status": exit_status,
            "collected_count": len(collected),
            "completed_node_count": len(completed),
            "failed_count": len(failed),
            "error_count": len(set(setup_errors) | set(teardown_errors)),
        })

    ledger_text = "".join(json.dumps(e, sort_keys=True) + "\n" for e in events)
    if truncate_ledger:
        ledger_text = ledger_text.rstrip("\n")
    (shard_dir / bgr.LEDGER).write_text(ledger_text, encoding="utf-8", newline="\n")
    (shard_dir / bgr.COLLECTED).write_text(
        "".join(n + "\n" for n in collected), encoding="utf-8", newline="\n"
    )
    timings = {
        "phases_secs": phases or {p: 0.1 for p in PHASES},
        "session_finished": session_finished,
        "unconfigured": unconfigured,
        "collected_count": len(collected),
        "completed_node_count": len(completed),
        "failed_count": len(failed),
        "error_count": len(set(setup_errors) | set(teardown_errors)),
        "collect_error_count": len(collect_errors),
        "internal_error_count": 0,
        "exit_status": exit_status,
        "pid": 999999,
        "elapsed_secs": 0.6,
    }
    (shard_dir / bgr.TIMINGS).write_text(
        json.dumps(timings, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    log_lines = [log_extra] if log_extra else []
    red_summary = (
        [f"FAILED {n} - AssertionError" for n in failed]
        + [f"ERROR {n} - RuntimeError" for n in setup_errors]
        + [f"ERROR {n} - RuntimeError" for n in teardown_errors]
        + [f"ERROR {ce}" for ce in collect_errors]
    )
    if red_summary and session_finished:
        log_lines.append("=========================== short test summary info ===========================")
        log_lines.extend(red_summary)
    (shard_dir / bgr.PYTEST_LOG).write_text(
        "\n".join(log_lines) + ("\n" if log_lines else ""),
        encoding="utf-8",
        newline="\n",
    )


def _write_green_steps(out: pathlib.Path, pytest_rc: int) -> None:
    (out / bgr.STEPS).write_text(
        f"pytest\t{pytest_rc}\t1\n"
        "redaction_sweep\t0\t1\n",
        encoding="utf-8",
        newline="\n",
    )


def test_merge_passing_and_empty_shard_reconciles_pass(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "out"
    s0 = out / "shards" / "qt"
    s1 = out / "shards" / "nonqt-0"
    s2 = out / "shards" / "nonqt-1"
    _write_fake_shard(s0, collected=["tests/test_qt.py::test_1"], passed=["tests/test_qt.py::test_1"], exit_status=0)
    _write_fake_shard(s1, collected=["tests/test_a.py::test_2", "tests/test_a.py::test_3"], passed=["tests/test_a.py::test_2", "tests/test_a.py::test_3"], exit_status=0)
    # Empty shard (pytest ExitCode.NO_TESTS_COLLECTED = 5) alongside non-empty passing shards
    _write_fake_shard(s2, collected=[], exit_status=5)

    merged = bgr.merge_shard_outputs(
        out,
        [
            {"name": "qt", "kind": "qt", "dir": s0, "rc": 0, "files": ["tests/test_qt.py"]},
            {"name": "nonqt-0", "kind": "nonqt", "dir": s1, "rc": 0, "files": ["tests/test_a.py"]},
            {"name": "nonqt-1", "kind": "nonqt", "dir": s2, "rc": 5, "files": ["tests/test_empty.py"]},
        ],
        wall_secs=0.75,
        workers=2,
    )
    assert merged["rc"] == 0
    assert merged["collected_count"] == 3
    _write_green_steps(out, merged["rc"])
    gate = bgr.reconcile(out, [])
    assert gate["verdict"] == "PASS", gate
    assert gate["exit_code"] == 0
    completion = json.loads((out / "pytest-completion.json").read_text(encoding="utf-8"))
    assert completion["collected_count"] == 3
    assert completion["completed_node_count"] == 3
    assert completion["unreconciled"] == []
    assert all(p in completion["phases_secs"] for p in PHASES)


def test_merge_mixed_reds_across_shards_and_known_now_passing(tmp_path: pathlib.Path) -> None:
    out = tmp_path / "out"
    s0 = out / "shards" / "qt"
    s1 = out / "shards" / "nonqt-0"
    _write_fake_shard(
        s0,
        collected=["tests/test_qt.py::test_known[a b]", "tests/test_qt.py::test_fixed"],
        passed=["tests/test_qt.py::test_fixed"],
        failed=["tests/test_qt.py::test_known[a b]"],
        exit_status=1,
        log_extra="File ▸ Open — unicode check",
    )
    _write_fake_shard(
        s1,
        collected=["tests/test_nonqt.py::test_new", "tests/test_nonqt.py::test_err"],
        failed=["tests/test_nonqt.py::test_new"],
        setup_errors=["tests/test_nonqt.py::test_err"],
        exit_status=1,
    )
    merged = bgr.merge_shard_outputs(
        out,
        [
            {"name": "qt", "kind": "qt", "dir": s0, "rc": 1, "files": ["tests/test_qt.py"]},
            {"name": "nonqt-0", "kind": "nonqt", "dir": s1, "rc": 1, "files": ["tests/test_nonqt.py"]},
        ],
        workers=2,
    )
    assert merged["rc"] == 1
    _write_green_steps(out, merged["rc"])
    known = tmp_path / "known.txt"
    known.write_text(
        "tests/test_qt.py::test_known[a b]  # spaced param id\n"
        "tests/test_qt.py::test_fixed\n",
        encoding="utf-8",
        newline="\n",
    )
    gate = bgr.reconcile(out, [known])
    assert gate["verdict"] == "FAIL", gate
    assert gate["known_reds_seen"] == ["tests/test_qt.py::test_known[a b]"]
    assert gate["unexpected_reds"] == [
        "tests/test_nonqt.py::test_err",
        "tests/test_nonqt.py::test_new",
    ]
    completion = json.loads((out / "pytest-completion.json").read_text(encoding="utf-8"))
    assert completion["unreconciled"] == []
    assert completion["known_reds_now_passing"] == ["tests/test_qt.py::test_fixed"]
    assert completion["failed_count"] == 2
    assert completion["error_count"] == 1


def test_merge_fail_closed_on_truncated_crash_and_timeout_shards(tmp_path: pathlib.Path) -> None:
    # 1. Truncated shard ledger -> INCOMPLETE, surviving red kept
    out1 = tmp_path / "trunc"
    _write_fake_shard(out1 / "shards" / "nonqt-0", collected=["tests/test_a.py::test_1"], passed=["tests/test_a.py::test_1"], exit_status=0)
    _write_fake_shard(out1 / "shards" / "nonqt-1", collected=["tests/test_b.py::test_bad"], failed=["tests/test_b.py::test_bad"], exit_status=1, truncate_ledger=True)
    m1 = bgr.merge_shard_outputs(
        out1,
        [
            {"name": "nonqt-0", "kind": "nonqt", "dir": out1 / "shards" / "nonqt-0", "rc": 0, "files": ["tests/test_a.py"]},
            {"name": "nonqt-1", "kind": "nonqt", "dir": out1 / "shards" / "nonqt-1", "rc": 1, "files": ["tests/test_b.py"]},
        ],
    )
    assert m1["session_finished"] is False
    _write_green_steps(out1, m1["rc"])
    g1 = bgr.reconcile(out1, [])
    assert g1["verdict"] == "INCOMPLETE", g1
    assert "tests/test_b.py::test_bad" in g1["unexpected_reds"]

    # 2. Crash at exit in one shard (rc=134 while exit_status=0) -> INCOMPLETE
    out2 = tmp_path / "crash"
    _write_fake_shard(out2 / "shards" / "nonqt-0", collected=["tests/test_a.py::test_1"], passed=["tests/test_a.py::test_1"], exit_status=0)
    _write_fake_shard(out2 / "shards" / "nonqt-1", collected=["tests/test_b.py::test_2"], passed=["tests/test_b.py::test_2"], exit_status=0)
    m2 = bgr.merge_shard_outputs(
        out2,
        [
            {"name": "nonqt-0", "kind": "nonqt", "dir": out2 / "shards" / "nonqt-0", "rc": 0, "files": ["tests/test_a.py"]},
            {"name": "nonqt-1", "kind": "nonqt", "dir": out2 / "shards" / "nonqt-1", "rc": 134, "files": ["tests/test_b.py"]},
        ],
    )
    assert m2["rc"] == 134
    _write_green_steps(out2, m2["rc"])
    g2 = bgr.reconcile(out2, [])
    assert g2["verdict"] == "INCOMPLETE", g2
    assert any("crash at exit" in r for r in g2["incomplete_reasons"]), g2

    # 3. Hang after sessionfinish -> INCOMPLETE with hang_after_session=True
    out3 = tmp_path / "hang_after"
    _write_fake_shard(out3 / "shards" / "nonqt-0", collected=["tests/test_a.py::test_1"], passed=["tests/test_a.py::test_1"], exit_status=0)
    _write_fake_shard(out3 / "shards" / "nonqt-1", collected=["tests/test_b.py::test_2"], passed=["tests/test_b.py::test_2"], exit_status=0, watchdog=True, unconfigured=False)
    m3 = bgr.merge_shard_outputs(
        out3,
        [
            {"name": "nonqt-0", "kind": "nonqt", "dir": out3 / "shards" / "nonqt-0", "rc": 0, "files": ["tests/test_a.py"]},
            {"name": "nonqt-1", "kind": "nonqt", "dir": out3 / "shards" / "nonqt-1", "rc": 124, "files": ["tests/test_b.py"]},
        ],
    )
    assert m3["rc"] == 124
    _write_green_steps(out3, m3["rc"])
    g3 = bgr.reconcile(out3, [])
    c3 = json.loads((out3 / "pytest-completion.json").read_text(encoding="utf-8"))
    assert g3["verdict"] == "INCOMPLETE", g3
    assert c3["timed_out"] is True and c3["hang_after_session"] is True

    # 4. Collection error in one shard -> FAIL with collect_errors, unreconciled=[]
    out4 = tmp_path / "collect_err"
    _write_fake_shard(out4 / "shards" / "nonqt-0", collected=["tests/test_a.py::test_1"], passed=["tests/test_a.py::test_1"], exit_status=0)
    _write_fake_shard(out4 / "shards" / "nonqt-1", collected=[], collect_errors=["tests/test_broken.py"], exit_status=2)
    m4 = bgr.merge_shard_outputs(
        out4,
        [
            {"name": "nonqt-0", "kind": "nonqt", "dir": out4 / "shards" / "nonqt-0", "rc": 0, "files": ["tests/test_a.py"]},
            {"name": "nonqt-1", "kind": "nonqt", "dir": out4 / "shards" / "nonqt-1", "rc": 2, "files": ["tests/test_broken.py"]},
        ],
    )
    assert m4["rc"] == 2
    _write_green_steps(out4, m4["rc"])
    g4 = bgr.reconcile(out4, [])
    c4 = json.loads((out4 / "pytest-completion.json").read_text(encoding="utf-8"))
    assert g4["verdict"] == "FAIL", g4
    assert c4["collect_errors"] == ["tests/test_broken.py"]
    assert c4["unreconciled"] == []


# --------------------------------------------------------------------------------------
# 7. End-to-end `scripts/exec/batch-gate` serial vs parallel parity (StubRepo).
# --------------------------------------------------------------------------------------

_TOOL_STUB = '''\
import sys
print("ok")
sys.exit(0)
'''


@contextlib.contextmanager
def _stub_repo(tmp_path: pathlib.Path, name: str):
    root = tmp_path / name / "repo"
    out = tmp_path / name / "out"
    (root / "src" / "pyfiji").mkdir(parents=True)
    (root / "src" / "pyfiji" / "__init__.py").write_text('"""stub"""\n', encoding="utf-8", newline="\n")
    (root / "pytest.ini").write_text("[pytest]\nmarkers =\n    qt: qt tests\n", encoding="utf-8", newline="\n")
    (root / ".gitignore").write_text(".venv\n", encoding="utf-8", newline="\n")
    (root / "tests").mkdir(exist_ok=True)
    (root / "tests" / "__init__.py").write_text("", encoding="utf-8", newline="\n")
    exec_dir = root / "scripts" / "exec"
    exec_dir.mkdir(parents=True)
    for src in (PY_WRAPPER, BATCH_GATE, REPORT):
        (exec_dir / src.name).write_bytes(src.read_bytes())
    (exec_dir / "known-red.txt").write_text("# empty\n", encoding="utf-8", newline="\n")
    (exec_dir / "worktree-known-red.txt").write_text("# empty\n", encoding="utf-8", newline="\n")
    tools_dir = root / "tools"
    tools_dir.mkdir()
    (tools_dir / "redaction_sweep.py").write_text(_TOOL_STUB, encoding="utf-8", newline="\n")
    git = subprocess.run(["git", "init", "-q", str(root)], capture_output=True, text=True)
    assert git.returncode == 0, git.stderr

    junction = root / ".venv"
    mk = subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(VENV)], capture_output=True, text=True)
    assert mk.returncode == 0, mk.stdout + mk.stderr
    try:
        yield root, out
    finally:
        if os.path.lexists(junction):
            os.rmdir(junction)
        assert (VENV / "Scripts" / "python.exe").is_file()


def _run_gate(root: pathlib.Path, out: pathlib.Path, **env_extra: str) -> tuple[int, dict, dict]:
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("PYTEST_", "BATCH_GATE_"))
        and k not in ("PYTHONPATH", "PYTHONUTF8")
    }
    env["QT_QPA_PLATFORM"] = "offscreen"
    env.update(env_extra)
    gate = root / "scripts" / "exec" / "batch-gate"
    proc = subprocess.run(
        [BASH, gate.as_posix(), root.as_posix(), out.as_posix()],
        cwd=str(root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    verdict = json.loads((out / "gate-verdict.json").read_text(encoding="utf-8"))
    completion = json.loads((out / "pytest-completion.json").read_text(encoding="utf-8"))
    return proc.returncode, verdict, completion


@pytest.mark.slow
@needs_gate_env
def test_e2e_batch_gate_serial_vs_parallel_reconcile_parity(tmp_path: pathlib.Path) -> None:
    """`BATCH_GATE_WORKERS=1`, `3`, and `auto` produce identical reconciled verdicts & counts."""
    with _stub_repo(tmp_path, "parity") as (root, _unused_out):
        tests_dir = root / "tests"
        # Qt-classified file (marked @pytest.mark.qt; no visible window opened)
        (tests_dir / "test_qt_serial.py").write_text(
            textwrap.dedent(
                """\
                import pytest

                @pytest.mark.qt
                def test_qt_pass():
                    assert 2 + 2 == 4

                @pytest.mark.qt
                @pytest.mark.parametrize("v", ["a b", "ok"])
                def test_qt_known(v):
                    assert v == "ok"
                """
            ),
            encoding="utf-8",
            newline="\n",
        )
        # Non-Qt files spread across multiple parallel shards (including an empty file)
        for i in range(4):
            (tests_dir / f"test_nonqt_{i}.py").write_text(
                textwrap.dedent(
                    f"""\
                    def test_ok_{i}():
                        assert {i} >= 0

                    def test_unicode_{i}():
                        assert "File ▸ Open — {i}"
                    """
                ),
                encoding="utf-8",
                newline="\n",
            )
        (tests_dir / "test_empty_file.py").write_text('"""Collects 0 tests."""\n', encoding="utf-8", newline="\n")
        (root / "scripts" / "exec" / "known-red.txt").write_text(
            "tests/test_qt_serial.py::test_qt_known[a b]  # authorized known red\n",
            encoding="utf-8",
            newline="\n",
        )

        out_serial = tmp_path / "parity" / "out-serial"
        out_par3 = tmp_path / "parity" / "out-par3"
        out_auto = tmp_path / "parity" / "out-auto"

        rc1, v1, c1 = _run_gate(root, out_serial, BATCH_GATE_WORKERS="1")
        rc3, v3, c3 = _run_gate(root, out_par3, BATCH_GATE_WORKERS="3")
        rca, va, ca = _run_gate(root, out_auto, BATCH_GATE_WORKERS="auto")

        assert rc1 == rc3 == rca == 0
        assert not (out_serial / "shards").exists()
        assert (out_par3 / "shards" / "plan.json").is_file()
        assert (out_auto / "shards" / "plan.json").is_file()

        plan3 = json.loads((out_par3 / "shards" / "plan.json").read_text(encoding="utf-8"))
        assert plan3["shards"][0]["name"] == "qt"
        assert plan3["shards"][0]["files"] == ["tests/test_qt_serial.py"]
        assert [s["kind"] for s in plan3["shards"][1:]] == ["nonqt", "nonqt", "nonqt"]

        for key in (
            "verdict",
            "exit_code",
            "pytest_raw_rc",
            "reds",
            "unexpected_reds",
            "unexpected_count",
            "known_reds_seen",
            "known_red_count",
        ):
            assert v1[key] == v3[key] == va[key], (key, v1[key], v3[key], va[key])
        assert v1["verdict"] == "PASS_WITH_KNOWN_REDS"

        for key in (
            "collected_count",
            "completed_node_count",
            "failed_count",
            "error_count",
            "ledger_reds",
            "log_reds",
            "unreconciled",
            "session_finished",
            "hang_after_session",
            "timed_out",
        ):
            assert c1[key] == c3[key] == ca[key], (key, c1[key], c3[key], ca[key])
        assert c1["collected_count"] == 11
        assert c1["completed_node_count"] == 11
        assert c1["unreconciled"] == []
        for phase in PHASES:
            assert phase in c3["phases_secs"] and c3["phases_secs"][phase] >= 0


@pytest.mark.slow
@needs_gate_env
def test_e2e_batch_gate_parallel_timeout_keeps_partial_reds(tmp_path: pathlib.Path) -> None:
    """Parallel timeout exits INCOMPLETE, preserves pre-timeout reds, and leaves no orphan."""
    with _stub_repo(tmp_path, "par-timeout") as (root, out):
        (root / "tests" / "test_fast_ok.py").write_text(
            "def test_ok():\n    assert True\n", encoding="utf-8", newline="\n"
        )
        (root / "tests" / "test_hang.py").write_text(
            textwrap.dedent(
                """\
                import time

                def test_a_fails_first():
                    assert False, "failed before hang"

                def test_b_hangs():
                    time.sleep(120)
                """
            ),
            encoding="utf-8",
            newline="\n",
        )
        rc, verdict, completion = _run_gate(
            root, out, BATCH_GATE_WORKERS="2", BATCH_GATE_PYTEST_CAP="5"
        )
        assert rc != 0
        assert verdict["verdict"] == "INCOMPLETE", verdict
        assert completion["timed_out"] is True
        assert completion["session_finished"] is False
        assert "tests/test_hang.py::test_a_fails_first" in completion["ledger_reds"]
        assert "tests/test_hang.py::test_a_fails_first" in verdict["unexpected_reds"]
