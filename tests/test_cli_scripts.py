"""CLI script runner flags (`--batch`, `--macro`, `--eval`, `--run`) on `python -m pyfiji`.

Verifies `src/pyfiji/__main__.py` against `ImageJ.java:725-799` without ever launching
Fiji or creating/showing a real Qt window.
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest

from pyfiji import __main__ as entry
from pyfiji.ij1 import executer, imagej, macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


@pytest.fixture(autouse=True)
def _clean_cli_state():
    saved_log_listener = IJ.log_listener
    saved_batch_mode = macro.batch_mode
    saved_exit = imagej.exit_when_quitting
    IJ.log_listener = None
    macro.batch_mode = False
    imagej.exit_when_quitting = False
    WindowManager.reset()
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    try:
        yield
    finally:
        IJ.log_listener = saved_log_listener
        macro.batch_mode = saved_batch_mode
        imagej.exit_when_quitting = saved_exit
        WindowManager.reset()
        IJ.logs.clear()
        IJ.get_error_message()
        macro.reset_abort()


def _worktree_env() -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC_ROOT)
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


def test_help_lists_all_script_runner_flags(capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for flag in ("--open", "--demo", "--no-prefs", "--ijpath",
                 "--batch", "--macro", "--eval", "--run"):
        assert flag in out


@pytest.mark.parametrize("flag", ["--batch", "--macro"])
def test_batch_and_macro_reject_more_than_two_arguments(flag, capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--no-prefs", flag, "a.ijm", "b", "c"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert f"{flag} takes SCRIPT [ARG]" in err


def test_batch_runs_ijm_macro_headless_without_qapplication(tmp_path, capsys, monkeypatch):
    def _forbid_qapp(*args, **kwargs):
        raise AssertionError("QApplication must not be created in --batch mode")

    monkeypatch.setattr("PySide6.QtWidgets.QApplication", _forbid_qapp)

    out_tif = tmp_path / "batch_out.tif"
    ijm_path = tmp_path / "process.ijm"
    ijm_path.write_text(
        f'newImage("t", "8-bit ramp", 16, 16, 1);\n'
        f'run("Invert");\n'
        f'run("Measure");\n'
        f'saveAs("Tiff", "{out_tif.as_posix()}");\n'
        f'print("ok");\n',
        encoding="utf-8",
    )

    prev_batch = macro.batch_mode
    prev_listener = IJ.log_listener
    rc = entry.main(["--no-prefs", "--batch", str(ijm_path)])
    assert rc == 0
    assert out_tif.is_file() and out_tif.stat().st_size > 0
    out = capsys.readouterr().out
    assert "ok" in out.splitlines()
    assert imagej.exit_when_quitting is False
    assert macro.batch_mode is prev_batch
    assert IJ.log_listener is prev_listener


def test_batch_passes_optional_argument_to_get_argument(tmp_path, capsys):
    ijm_path = tmp_path / "arg_check.ijm"
    ijm_path.write_text('print("ARG=" + getArgument());\n', encoding="utf-8")

    rc = entry.main(["--no-prefs", "--batch", str(ijm_path), "hello-arg"])
    assert rc == 0
    assert "ARG=hello-arg" in capsys.readouterr().out.splitlines()

    rc2 = entry.main(["--no-prefs", "--batch", str(ijm_path)])
    assert rc2 == 0
    assert "ARG=" in capsys.readouterr().out.splitlines()


def test_batch_subprocess_runs_headless_and_skips_pyside6(tmp_path):
    out_tif = tmp_path / "sub_out.tif"
    ijm_path = tmp_path / "sub.ijm"
    ijm_path.write_text(
        f'newImage("s", "8-bit white", 8, 8, 1);\n'
        f'saveAs("Tiff", "{out_tif.as_posix()}");\n'
        f'print("sub-ok:" + getArgument());\n',
        encoding="utf-8",
    )

    proc = subprocess.run(
        [sys.executable, "-m", "pyfiji", "--no-prefs", "--batch", str(ijm_path), "p1"],
        env=_worktree_env(),
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert "sub-ok:p1" in proc.stdout.splitlines()
    assert out_tif.is_file() and out_tif.stat().st_size > 0

    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; from pyfiji.__main__ import main; "
                f"rc = main(['--no-prefs', '--batch', {str(ijm_path)!r}, 'p2']); "
                "assert rc == 0; "
                "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
                "assert qt == [], qt"
            ),
        ],
        env=_worktree_env(),
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert probe.returncode == 0, probe.stderr
    assert "sub-ok:p2" in probe.stdout.splitlines()


def test_batch_delegates_python_script_to_run_macro_file(tmp_path, monkeypatch):
    seen = []

    def _fake_run_macro_file(path, arg=None):
        seen.append((path, arg, macro.batch_mode))
        return None

    monkeypatch.setattr(IJ, "run_macro_file", _fake_run_macro_file)
    py_path = tmp_path / "script.py"
    rc = entry.main(["--no-prefs", "--batch", str(py_path), "arg1"])
    assert rc == 0
    assert seen == [(str(py_path), "arg1", True)]
    assert macro.batch_mode is False


def test_batch_restores_state_on_error_and_supports_eval_and_run(tmp_path, capsys, monkeypatch):
    def _boom(path, arg=None):
        raise RuntimeError("boom")

    custom_logs = []
    monkeypatch.setattr(IJ, "run_macro_file", _boom)
    IJ.log_listener = custom_logs.append
    macro.batch_mode = False

    with pytest.raises(RuntimeError, match="boom"):
        entry.main(["--no-prefs", "--batch", str(tmp_path / "err.ijm")])

    assert IJ.log_listener.__self__ is custom_logs
    assert macro.batch_mode is False

    IJ.log_listener = None
    ran_cmds = []
    monkeypatch.undo()
    monkeypatch.setattr(executer, "run", lambda cmd: ran_cmds.append(cmd))

    ijm_path = tmp_path / "with_eval.ijm"
    ijm_path.write_text('return "file-rtn";\n', encoding="utf-8")

    rc = entry.main([
        "--no-prefs",
        "--batch", str(ijm_path),
        "--eval", 'return "eval-rtn";',
        "--run", "Invert",
    ])
    assert rc == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == ["file-rtn", "eval-rtn"]
    assert ran_cmds == ["Invert"]
    assert IJ.log_listener is None
    assert macro.batch_mode is False


def test_gui_macro_eval_and_run_wire_after_startup_status(tmp_path, capsys, monkeypatch):
    events = []

    class _FakeRect:
        def height(self):
            return 100

    class _FakeApp:
        def __init__(self, argv):
            events.append(("QApplication", argv))

        def exec(self):
            events.append(("app.exec",))
            return 7

    class _FakeMainWindow:
        def move(self, x, y):
            events.append(("win.move", x, y))

        def show(self):
            events.append(("win.show",))

        def show_startup_status(self):
            events.append(("win.show_startup_status",))

        def y(self):
            return 60

        def frameGeometry(self):
            return _FakeRect()

    import pyfiji.ui.main_window as main_window_mod

    monkeypatch.setattr("PySide6.QtWidgets.QApplication", _FakeApp)
    monkeypatch.setattr(main_window_mod, "MainWindow", _FakeMainWindow)

    def _fake_run_macro_file(path, arg=None):
        events.append(("IJ.run_macro_file", path, arg, macro.batch_mode))
        return None

    def _fake_run_macro(self, code, arg):
        events.append(("Macro_Runner.run_macro", code, arg, macro.batch_mode))
        return "42"

    def _fake_exec_run(cmd):
        events.append(("executer.run", cmd, macro.batch_mode))

    monkeypatch.setattr(IJ, "run_macro_file", _fake_run_macro_file)
    monkeypatch.setattr(Macro_Runner, "run_macro", _fake_run_macro)
    monkeypatch.setattr(executer, "run", _fake_exec_run)

    macro_path = tmp_path / "startup.ijm"
    rc = entry.main([
        "--no-prefs",
        "--macro", str(macro_path), "m-arg",
        "--eval", "return 42;",
        "--run", "About ImageJ...",
    ])

    assert rc == 7
    assert imagej.exit_when_quitting is True
    assert macro.batch_mode is False
    assert capsys.readouterr().out.splitlines() == ["42"]
    assert events == [
        ("QApplication", [sys.argv[0]]),
        ("win.move", 60, 60),
        ("win.show",),
        ("win.show_startup_status",),
        ("IJ.run_macro_file", str(macro_path), "m-arg", True),
        ("Macro_Runner.run_macro", "return 42;", "", False),
        ("executer.run", "About ImageJ...", False),
        ("app.exec",),
    ]


# --- GUI-launch guard when Qt is absent (`pyproject.toml`'s `gui` extra) -------------

#: Runs `main` in a child interpreter whose `sys.meta_path` refuses `PySide6` outright,
#: which is what a bare `pip install fijera` looks like from inside the process. A
#: `--no-prefs` is passed on the GUI arm deliberately: the guard sits after every prefs
#: path, and the test must not read or write the developer's own `IJ_Prefs.txt`.
_QT_BLOCKED = """
import sys

class _NoQt:
    def find_spec(self, name, path=None, target=None):
        if name == "PySide6" or name.startswith("PySide6."):
            raise ModuleNotFoundError("No module named 'PySide6'", name=name)
        return None

sys.meta_path.insert(0, _NoQt())
for _m in [k for k in sys.modules if k == "PySide6" or k.startswith("PySide6.")]:
    del sys.modules[_m]

from pyfiji.__main__ import main

raise SystemExit(main(%r, prog=%r, brand=%r))
"""


def _run_without_qt(argv, prog="fijera"):
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    src = str(SRC_ROOT)
    env["PYTHONPATH"] = src if not existing else src + os.pathsep + existing
    return subprocess.run(
        [sys.executable, "-c", _QT_BLOCKED % (argv, prog, "Fijera" if prog == "fijera" else "PyFiji")],
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
        cwd=str(REPO_ROOT),
    )


@pytest.mark.parametrize("prog", ["fijera", "pyfiji"])
def test_gui_launch_without_pyside6_exits_2_with_install_hint(prog):
    proc = _run_without_qt(["--no-prefs"], prog=prog)

    assert proc.returncode == 2, proc.stderr
    assert proc.stderr.startswith(f"{prog}: error:")
    assert 'pip install "fijera[gui]"' in proc.stderr
    assert 'pip install "pyfiji[gui]"' not in proc.stderr
    assert "desktop GUI requires Qt" in proc.stderr
    # A named error, not a traceback.
    assert "Traceback" not in proc.stderr
    assert "ModuleNotFoundError" not in proc.stderr


def test_batch_eval_still_runs_without_pyside6():
    proc = _run_without_qt(["--no-prefs", "--batch", "--eval", "print(20+22);"])

    assert proc.returncode == 0, proc.stderr
    assert "42" in proc.stdout.splitlines()
    assert "fijera[gui]" not in proc.stderr
