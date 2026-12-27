"""The crash logger: log file, native-fault file, hooks, GUI-thread dialog and the `_log` bridge.

Pure-offline and offscreen-safe. No dialog is ever shown or executed, and the system clipboard
is replaced by an in-memory stub.
"""
from __future__ import annotations

import faulthandler
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication, QDialog

from pyfiji import __version__
from pyfiji.ij1 import prefs
from pyfiji.ui import crash_log, theme
from pyfiji.ui.main_window import MainWindow

SRC = str(Path(crash_log.__file__).resolve().parents[2])
MAIN_SRC = Path(crash_log.__file__).resolve().parents[1] / "__main__.py"

SEGV = "Fatal Python error: Segmentation fault\n\nCurrent thread 0x1 (most recent call first):\n"
WIN_AV = "Windows fatal exception: access violation\n\nThread 0x1 (most recent call first):\n"


@pytest.fixture(autouse=True)
def _clean_crash_log(app):
    was_enabled = faulthandler.is_enabled()
    orig_hook, orig_thread_hook = sys.excepthook, threading.excepthook
    yield
    try:
        crash_log.uninstall()
        theme.reset_theme(QApplication.instance())
    finally:
        sys.excepthook, threading.excepthook = orig_hook, orig_thread_hook
        if was_enabled and not faulthandler.is_enabled():
            faulthandler.enable()


class _Clipboard:
    def __init__(self):
        self.text = None

    def setText(self, text):        self.text = text


@pytest.fixture
def clipboard(monkeypatch):
    stub = _Clipboard()
    monkeypatch.setattr(QApplication, "clipboard", staticmethod(lambda: stub))
    return stub


class _Capture:
    def __init__(self):
        self.calls = []
        self.threads = []

    def __call__(self, summary, report, log_path, parent):
        self.calls.append((summary, report, log_path, parent))
        self.threads.append(QThread.currentThread())


def _install(app, tmp_path, presenter, **kw):
    return crash_log.install(
        app=app,
        log_path=tmp_path / "crash.log",
        enable_faulthandler=False,
        dialog_presenter=presenter,
        **kw,
    )


def _raise_boom(msg="boom"):
    try:
        raise RuntimeError(msg)
    except RuntimeError:
        return sys.exc_info()


# --------------------------------------------------------------- 1. zero-Qt, zero-prefs


def _run(code: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", f"import sys; sys.path.insert(0, {SRC!r})\n" + code],
        capture_output=True, text=True, timeout=60,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
    )


def test_import_is_qt_free_and_reads_no_prefs():
    proc = _run(
        "import sys\n"
        "import pyfiji.ui.crash_log\n"
        "from pyfiji.ij1 import prefs\n"
        "assert 'PySide6' not in sys.modules, 'Qt imported'\n"
        "assert prefs._read == [], prefs._read\n"
        "print('ok')\n"
    )
    assert proc.returncode == 0, proc.stderr
    assert "ok" in proc.stdout


def test_info_json_reports_crash_log_without_qt_or_prefs():
    proc = _run(
        "import io, sys, json, contextlib\n"
        "from pyfiji import __main__ as entry\n"
        "from pyfiji.ij1 import prefs\n"
        "from pyfiji.ui import crash_log\n"
        "before = list(prefs._read)\n"
        "crash_log.crash_log_status()\n"
        "crash_log.default_crash_log_path(env={'FIJERA_CRASH_LOG': 'x'})\n"
        "assert prefs._read == before, 'crash_log read prefs'\n"
        "buf = io.StringIO()\n"
        "with contextlib.redirect_stdout(buf):\n"
        "    entry.main(['--info', '--json'])\n"
        "assert 'PySide6' not in sys.modules, 'Qt imported'\n"
        # `--info` itself reads some option defaults; crash_log must add none of its own.
        "assert not [k for k in prefs._read if 'crash' in k.lower()], prefs._read\n"
        "print('JSON:' + json.dumps(json.loads(buf.getvalue())['crash_log']))\n"
    )
    assert proc.returncode == 0, proc.stderr
    line = next(x for x in proc.stdout.splitlines() if x.startswith("JSON:"))
    info = json.loads(line[5:])
    assert set(info) >= {
        "path", "exists", "size_bytes", "native_path", "native_exists", "native_size_bytes",
    }
    if not os.environ.get(crash_log.ENV_VAR):
        assert Path(info["path"]).parent.name == "Fijera"
        assert Path(info["path"]).name == "crash.log"


# --------------------------------------------------------------------- 2. paths


def test_default_path_is_pyfiji_owned(monkeypatch):
    monkeypatch.delenv(crash_log.ENV_VAR, raising=False)
    p = crash_log.default_crash_log_path()
    assert p == Path(prefs.pyfiji_prefs_dir()) / "crash.log"
    assert p.name != "IJ_Prefs.txt"
    assert ".imagej" not in p.parts


def test_native_path_is_distinct_sibling(tmp_path):
    log = tmp_path / "crash.log"
    native = crash_log.native_fault_log_path(log)
    assert native == tmp_path / "crash-native.log"
    assert native != log


def test_env_override(monkeypatch, tmp_path):
    target = tmp_path / "custom.log"
    assert crash_log.default_crash_log_path(env={crash_log.ENV_VAR: str(target)}) == target
    monkeypatch.setenv(crash_log.ENV_VAR, str(target))
    assert crash_log.default_crash_log_path() == target
    assert crash_log.native_fault_log_path() == tmp_path / "custom-native.log"


# --------------------------------------------------- 3. formatting, privacy, rotation


def test_report_has_context_and_no_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("FIJERA_TEST_SECRET", "hunter2-top-secret")
    log = tmp_path / "crash.log"
    exc = _raise_boom()
    report = crash_log.format_crash_report(
        source="unit", exc_type=exc[0], exc_value=exc[1], exc_tb=exc[2],
        log_path=log, command="Gaussian Blur...", thread_name="worker-7",
    )
    assert __version__ in report
    assert f"Python: {sys.version.split()[0]}" in report
    assert "Source: unit" in report
    assert "Thread: worker-7" in report
    assert "Gaussian Blur..." in report
    assert str(log) in report
    assert "RuntimeError: boom" in report and "Traceback" in report
    assert "hunter2-top-secret" not in report


def test_write_rotates_with_faulthandler_active(tmp_path):
    log = tmp_path / "crash.log"
    native = tmp_path / "crash-native.log"
    was_enabled = faulthandler.is_enabled()
    try:
        assert crash_log.enable_fault_handler(native)
        for i in range(4):
            assert crash_log.write_crash_report(f"report {i} é" + "x" * 50, log, max_bytes=100) == log
        assert (tmp_path / "crash.log.1").is_file()
        assert log.stat().st_size < 400
        assert "é" in (tmp_path / "crash.log.1").read_text(encoding="utf-8")
    finally:
        crash_log.disable_fault_handler()
        if was_enabled and not faulthandler.is_enabled():
            faulthandler.enable()


def test_unwritable_destination_returns_none(tmp_path):
    assert crash_log.write_crash_report("x", tmp_path) is None


# ------------------------------------------------------------------- 4. hooks


def test_sys_excepthook_logs_and_presents_on_gui_thread(app, tmp_path):
    cap = _Capture()
    orig = sys.excepthook
    _install(app, tmp_path, cap)
    assert sys.excepthook is not orig
    sys.excepthook(*_raise_boom("hook boom"))
    assert "hook boom" in (tmp_path / "crash.log").read_text(encoding="utf-8")
    app.processEvents()
    assert len(cap.calls) == 1
    summary, report, log_path, _parent = cap.calls[0]
    assert "hook boom" in summary and "hook boom" in report
    assert log_path == tmp_path / "crash.log"
    assert cap.threads[0] == app.thread()


@pytest.mark.parametrize("exc_type", [KeyboardInterrupt, SystemExit])
def test_interrupts_pass_through(app, tmp_path, exc_type):
    cap = _Capture()
    seen = []
    orig = sys.excepthook
    sys.excepthook = lambda *a: seen.append(a[0])
    try:
        _install(app, tmp_path, cap)
        sys.excepthook(exc_type, exc_type(), None)
        app.processEvents()
    finally:
        crash_log.uninstall()
        sys.excepthook = orig
    assert seen == [exc_type]
    assert not (tmp_path / "crash.log").exists()
    assert cap.calls == []


def test_worker_thread_exception_presents_on_gui_thread(app, tmp_path):
    cap = _Capture()
    _install(app, tmp_path, cap)

    def work():
        raise RuntimeError("worker boom")

    t = threading.Thread(target=work, name="crash-test-worker")
    t.start()
    t.join(10)
    app.processEvents()
    text = (tmp_path / "crash.log").read_text(encoding="utf-8")
    assert "worker boom" in text and "crash-test-worker" in text
    assert len(cap.calls) == 1
    assert cap.threads[0] == app.thread()


def test_uninstall_restores_both_hooks(app, tmp_path):
    orig_hook, orig_thread = sys.excepthook, threading.excepthook
    _install(app, tmp_path, _Capture())
    assert crash_log.is_installed()
    crash_log.uninstall()
    assert not crash_log.is_installed()
    assert sys.excepthook is orig_hook
    assert threading.excepthook is orig_thread


# ------------------------------------------------ 5. re-entrancy, caps, flood


def test_presenter_that_raises_does_not_recurse_and_clears_flag(app, tmp_path):
    calls = []

    def bad(summary, report, log_path, parent):
        calls.append(summary)
        raise ValueError("presenter broke")

    _install(app, tmp_path, bad)
    sys.excepthook(*_raise_boom("first"))
    app.processEvents()
    assert len(calls) == 1
    assert crash_log._dialog_open is False


def test_errors_while_dialog_open_are_still_logged(app, tmp_path):
    calls = []
    observed_open = []

    def presenter(summary, report, log_path, parent):
        calls.append(summary)
        observed_open.append(crash_log._dialog_open)
        sys.excepthook(*_raise_boom("nested"))  # logged, but no overlapping dialog
        app.processEvents()

    _install(app, tmp_path, presenter)
    sys.excepthook(*_raise_boom("outer"))
    app.processEvents()
    text = (tmp_path / "crash.log").read_text(encoding="utf-8")
    assert observed_open == [True]
    assert "outer" in text and "nested" in text
    assert len(calls) == 1
    assert crash_log._dialog_open is False


def test_dialogs_per_summary_are_capped(app, tmp_path):
    cap = _Capture()
    _install(app, tmp_path, cap)
    assert crash_log.MAX_DIALOGS_PER_SUMMARY == 3
    for _ in range(6):
        sys.excepthook(*_raise_boom("same"))
        app.processEvents()
    assert len(cap.calls) == 3
    assert (tmp_path / "crash.log").read_text(encoding="utf-8").count("Fijera crash report") == 6


def test_session_report_cap_bounds_the_disk(app, tmp_path, monkeypatch):
    monkeypatch.setattr(crash_log, "MAX_SESSION_REPORTS", 3)
    crash_log.install(app=app, log_path=tmp_path / "crash.log", enable_faulthandler=False,
                      show_dialog=False)
    for i in range(8):
        sys.excepthook(*_raise_boom(f"flood {i}"))
    text = (tmp_path / "crash.log").read_text(encoding="utf-8")
    assert text.count("Fijera crash report") == 3
    assert text.count("further reports are not written") == 1


def test_deleted_bridge_is_survivable(app, tmp_path):
    import shiboken6

    cap = _Capture()
    _install(app, tmp_path, cap)
    shiboken6.delete(crash_log._bridge)
    crash_log._dispatch_dialog("summary", "report", None)  # must not raise
    app.processEvents()
    assert cap.calls == []


# --------------------------------------------------- 6. MainWindow._log bridge


@pytest.fixture
def win(app):
    w = MainWindow()
    yield w
    w.close()
    w.deleteLater()


def test_log_without_install_only_prints(win, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv(crash_log.ENV_VAR, str(tmp_path / "crash.log"))
    win._log("Exception\n \nTraceback (most recent call last):\nValueError: bad")
    assert "ValueError: bad" in capsys.readouterr().err
    assert not (tmp_path / "crash.log").exists()


def test_log_exception_is_reported_directly(app, win, tmp_path):
    cap = _Capture()
    _install(app, tmp_path, cap)
    win._log("Exception\n \nValueError: bad")
    app.processEvents()
    assert "ValueError: bad" in (tmp_path / "crash.log").read_text(encoding="utf-8")
    assert len(cap.calls) == 1 and "ValueError: bad" in cap.calls[0][0]


def test_log_exception_from_worker_thread(app, win, tmp_path):
    cap = _Capture()
    _install(app, tmp_path, cap)
    t = threading.Thread(target=win._log, args=("Exception\n \nValueError: bad",))
    t.start()
    t.join(10)
    app.processEvents()
    assert "ValueError: bad" in (tmp_path / "crash.log").read_text(encoding="utf-8")
    assert len(cap.calls) == 1 and "ValueError: bad" in cap.calls[0][0]
    assert cap.threads[0] == app.thread()


def test_plain_log_does_not_report(app, win, tmp_path):
    cap = _Capture()
    _install(app, tmp_path, cap)
    win._log("hello")
    app.processEvents()
    assert not (tmp_path / "crash.log").exists()
    assert cap.calls == []


# ---------------------------------------------------------- 7. native faults


def test_fault_handler_cleanup_is_idempotent(tmp_path):
    native = tmp_path / "crash-native.log"
    was_enabled = faulthandler.is_enabled()
    try:
        assert crash_log.enable_fault_handler(native)
        assert native.is_file()
        crash_log.disable_fault_handler()
        crash_log.disable_fault_handler()
        assert not native.exists()
        assert faulthandler.is_enabled() == was_enabled
    finally:
        crash_log.disable_fault_handler()
        if was_enabled and not faulthandler.is_enabled():
            faulthandler.enable()


@pytest.mark.parametrize("content", [SEGV, WIN_AV])
def test_previous_fault_is_archived_once(tmp_path, content):
    native = tmp_path / "crash-native.log"
    native.write_text(content, encoding="utf-8")
    result = crash_log.consume_previous_fault(native)
    assert result is not None
    text, archived = result
    assert content.splitlines()[0] in text
    assert archived == tmp_path / "crash-previous.log" and archived.is_file()
    assert crash_log.consume_previous_fault(native) is None


def test_non_fatal_content_is_left_alone(tmp_path):
    native = tmp_path / "crash-native.log"
    native.write_text("just some noise\n", encoding="utf-8")
    assert crash_log.consume_previous_fault(native) is None
    assert native.read_text(encoding="utf-8") == "just some noise\n"


def test_startup_consumes_previous_fault_before_install():
    src = MAIN_SRC.read_text(encoding="utf-8")
    assert 0 <= src.index("crash_log.consume_previous_fault(") < src.index("crash_log.install(")


# ----------------------------------------------------------------- 8. dialog


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_crash_dialog_widget(app, tmp_path, clipboard, mode):
    theme.apply_theme(mode, app)
    log = tmp_path / "crash.log"
    report = "Fijera crash report\nRuntimeError: boom\n"
    dlg = crash_log.build_crash_dialog("RuntimeError: boom", report, log)
    try:
        assert isinstance(dlg, QDialog)
        assert dlg.summary_label.text() == "RuntimeError: boom"
        assert str(log) in dlg.log_path_label.text()
        assert dlg.details_box.isReadOnly()
        assert dlg.details_box.toPlainText() == report
        assert dlg.continue_button is not None
        assert dlg.styleSheet() == ""
        dlg.copy_button.click()
        assert clipboard.text == report
        assert dlg.copy_button.text() == "Copied!"
        dlg.copy_path_button.click()
        assert clipboard.text == str(log)
        assert dlg.copy_path_button.text() == "Copied!"
    finally:
        dlg.deleteLater()
