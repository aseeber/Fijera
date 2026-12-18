"""SCAFFOLDING — the crash logger: every uncaught error lands in a file, a native fault leaves a trace, and a copyable dialog tells the user.

Fiji shows an uncaught exception in a window you can select text from; PyFiji printed it to a
console nobody looks at, and a native crash (a Qt or NumPy segfault) left nothing at all.
This module is the whole answer, and it is deliberately boring:

* ``crash.log`` in PyFiji's own directory (``prefs.pyfiji_prefs_dir()``, or ``$FIJERA_CRASH_LOG``)
  gets one report per uncaught Python exception, rotated at 2 MiB to ``crash.log.1``. It is
  **never** ``IJ_Prefs.txt`` and never inside ``~/.imagej/``: Fiji's files are never written.
* ``crash-native.log`` beside it is handed to :mod:`faulthandler`. It is a *separate* file
  so that rotating ``crash.log`` never moves a file a descriptor is open on (WinError 32 on
  Windows, a renamed inode on POSIX). At the next start :func:`consume_previous_fault` finds
  a fault traceback in it and archives it to ``crash-previous.log``.
* :func:`build_crash_dialog` is a copyable, theme-aware dialog built on the active palette.

**Import discipline.** No Qt at the top level and no preference read at import time: the
path helpers and :func:`crash_log_status` are pure stdlib stat calls, which is what lets
``--info`` report the log from a bare wheel. Every Qt class is built lazily inside a cached
factory, and the preference module is imported inside the function that needs it.

**Threads.** A report may be raised on a worker thread (``MainWindow._log`` is called from
command threads), but a ``QDialog`` may only be built on the GUI thread. Dialog
presentation therefore always goes through a signal on a bridge ``QObject`` that lives on
the GUI thread; the disk write is thread-safe behind a lock and happens on the caller.
"""
from __future__ import annotations

import atexit
import datetime
import faulthandler
import functools
import io
import os
import platform
import sys
import threading
import traceback
import weakref
from pathlib import Path
from typing import Any

ENV_VAR = "FIJERA_CRASH_LOG"
MAX_LOG_BYTES = 2 * 1024 * 1024
MAX_SESSION_REPORTS = 50
NATIVE_FAULT_MARKERS = ("Fatal Python error:", "Windows fatal exception:")
MAX_DIALOGS_PER_SUMMARY = 3
_TAIL_BYTES = 64 * 1024

_lock = threading.Lock()
_hook_local = threading.local()

# Module state. Plain globals rather than a class: there is exactly one process.
_installed = False
_dialog_open = False
_show_dialog = True
_session_reports = 0
_dialog_summary_counts: dict[str, int] = {}
_truncation_noted = False
_log_path: Path | None = None
_bridge: Any = None
_presenter: Any = None
_parent_ref: Any = None
_prev_excepthook: Any = None
_prev_thread_hook: Any = None
_our_excepthook: Any = None
_our_thread_hook: Any = None
_fault_file: Any = None
_fault_path: Path | None = None
_fault_enabled = False
_fault_was_enabled = False
_atexit_registered = False


# --------------------------------------------------------------------------- paths


def default_crash_log_path(*, env=None) -> Path:
    """`$FIJERA_CRASH_LOG` if set and non-empty, else `<pyfiji prefs dir>/crash.log`."""
    environ = os.environ if env is None else env
    value = environ.get(ENV_VAR)
    if value:
        return Path(value).expanduser()
    from pyfiji.ij1 import prefs

    return Path(prefs.pyfiji_prefs_dir()) / "crash.log"


def native_fault_log_path(log_path: Path | None = None, *, env=None) -> Path:
    """The `faulthandler` file, a sibling of `crash.log` (`crash-native.log` by default)."""
    p = Path(log_path) if log_path is not None else default_crash_log_path(env=env)
    return p.with_name(f"{p.stem}-native{p.suffix or '.log'}")


def _stat_size(p: Path) -> tuple[bool, int]:
    try:
        if p.is_file():
            size = p.stat().st_size
            return size > 0, size
    except OSError:
        pass
    return False, 0


def crash_log_status(path: Path | None = None, *, env=None) -> dict[str, Any]:
    """Stat both files without opening them, loading prefs or importing Qt."""
    p = Path(path) if path is not None else default_crash_log_path(env=env)
    np_ = native_fault_log_path(p)
    exists, size = _stat_size(p)
    native_exists, native_size = _stat_size(np_)
    return {
        "path": str(p),
        "exists": exists,
        "size_bytes": size,
        "native_path": str(np_),
        "native_exists": native_exists,
        "native_size_bytes": native_size,
    }


def _rotate_if_needed(path: Path, max_bytes: int = MAX_LOG_BYTES) -> None:
    try:
        if path.is_file() and path.stat().st_size >= max_bytes:
            os.replace(path, path.with_name(path.name + ".1"))
    except OSError:
        pass


# ------------------------------------------------------------------ formatting


def _qt_description() -> str:
    if "PySide6.QtWidgets" not in sys.modules:
        return "not loaded"
    try:
        qt_core = sys.modules.get("PySide6.QtCore")
        version = qt_core.qVersion() if qt_core is not None else "?"
        pyside = getattr(sys.modules.get("PySide6"), "__version__", "?")
        platform_name = "?"
        qt_widgets = sys.modules["PySide6.QtWidgets"]
        app = qt_widgets.QApplication.instance()
        if app is not None:
            platform_name = app.platformName()
        return f"Qt {version}, PySide6 {pyside}, platform {platform_name}"
    except Exception:
        return "unavailable"


def format_crash_report(
    *,
    source: str,
    exc_type=None,
    exc_value=None,
    exc_tb=None,
    traceback_text: str | None = None,
    log_path: Path | None = None,
    command: str | None = None,
    thread_name: str | None = None,
) -> str:
    """One self-contained report. Never dumps the environment."""
    try:
        from pyfiji import __version__ as version
    except Exception:
        version = "unknown"
    try:
        from pyfiji.ui import theme

        theme_text = f"{theme.current_theme().name} ({theme.current_mode()})"
    except Exception:
        theme_text = "unavailable"
    if command is None and "pyfiji.ij1.executer" in sys.modules:
        try:
            command = sys.modules["pyfiji.ij1.executer"].get_command()
        except Exception:
            command = None
    if traceback_text is None:
        if exc_type is not None or exc_value is not None:
            traceback_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        else:
            traceback_text = "(no traceback)\n"
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    lines = [
        "=" * 72,
        f"Fijera crash report - {stamp}",
        f"Source: {source}",
        f"Thread: {thread_name or threading.current_thread().name}",
        f"Last command: {command or '(none)'}",
        f"Fijera: {version}",
        f"Python: {platform.python_version()}",
        f"Platform: {sys.platform} ({platform.platform()})",
        f"Qt: {_qt_description()}",
        f"Theme: {theme_text}",
        f"Crash log: {log_path if log_path is not None else '(not written)'}",
        "-" * 72,
        traceback_text.rstrip("\n"),
    ]
    return "\n".join(lines) + "\n"


def write_crash_report(
    report: str, path: Path | None = None, *, max_bytes: int = MAX_LOG_BYTES
) -> Path | None:
    """Append `report` to the log. Never raises; returns the path, or `None` on failure."""
    written: Path | None = None
    try:
        target = Path(path) if path is not None else default_crash_log_path()
        with _lock:
            target.parent.mkdir(parents=True, exist_ok=True)
            _rotate_if_needed(target, max_bytes)
            with open(target, "a", encoding="utf-8") as fh:
                fh.write(report + "\n")
                fh.flush()
            written = target
    except Exception:
        written = None
    _echo_stderr(report)
    return written


def _echo_stderr(text: str) -> None:
    stream = sys.__stderr__
    if stream is None:
        return
    try:
        stream.write(text if text.endswith("\n") else text + "\n")
        stream.flush()
    except (OSError, ValueError):
        pass


# --------------------------------------------------------------- native faults


def consume_previous_fault(native_path: Path | None = None) -> tuple[str, Path] | None:
    """If the last run left a fault traceback, archive it and return `(text, archive)`.

    Must run before :func:`enable_fault_handler` opens the file.
    """
    try:
        np_ = Path(native_path) if native_path is not None else native_fault_log_path()
        if not np_.is_file() or np_.stat().st_size <= 0:
            return None
        size = np_.stat().st_size
        with open(np_, "rb") as fh:
            if size > _TAIL_BYTES:
                fh.seek(size - _TAIL_BYTES)
            text = fh.read().decode("utf-8", errors="replace")
        if not any(marker in text for marker in NATIVE_FAULT_MARKERS):
            return None
        archived = np_.with_name("crash-previous.log")
        try:
            os.replace(np_, archived)
        except OSError:
            archived = np_
        return text, archived
    except Exception:
        return None


def enable_fault_handler(native_path: Path) -> bool:
    """Point `faulthandler` at `native_path`. Idempotent; `False` if it cannot be done."""
    global _fault_file, _fault_path, _fault_enabled, _fault_was_enabled
    disable_fault_handler()
    try:
        native_path = Path(native_path)
        native_path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(native_path, "a", encoding="utf-8")
        try:
            was_enabled = faulthandler.is_enabled()
            faulthandler.enable(file=fh, all_threads=True)
        except (OSError, RuntimeError, ValueError, io.UnsupportedOperation):
            fh.close()
            return False
    except (OSError, RuntimeError, ValueError, io.UnsupportedOperation):
        return False
    _fault_file, _fault_path = fh, native_path
    _fault_enabled, _fault_was_enabled = True, was_enabled
    return True


def disable_fault_handler() -> None:
    """Strictly idempotent: safe from both `uninstall` and `atexit`."""
    global _fault_file, _fault_path, _fault_enabled, _fault_was_enabled
    if not _fault_enabled and _fault_file is None:
        return
    fh, path, was_enabled = _fault_file, _fault_path, _fault_was_enabled
    _fault_file, _fault_path, _fault_enabled, _fault_was_enabled = None, None, False, False
    try:
        faulthandler.disable()
    except Exception:
        pass
    if was_enabled:
        try:
            faulthandler.enable()
        except Exception:
            pass
    try:
        if fh is not None:
            fh.close()
    except Exception:
        pass
    try:
        if path is not None and path.is_file() and path.stat().st_size == 0:
            path.unlink()
    except OSError:
        pass


# ------------------------------------------------------------------------ dialog


def build_crash_dialog(
    summary: str,
    report: str,
    log_path: Path | None = None,
    *,
    title: str = "Fijera — Unexpected Error",
    parent=None,
):
    """A modal-capable, copyable dialog. Never shown or executed here."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtWidgets import (
        QApplication,
        QDialog,
        QHBoxLayout,
        QLabel,
        QPlainTextEdit,
        QPushButton,
        QVBoxLayout,
    )

    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumSize(560, 360)
    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(12, 12, 12, 12)
    layout.setSpacing(8)

    dlg.summary_label = QLabel(summary)
    font = dlg.summary_label.font()
    font.setBold(True)
    dlg.summary_label.setFont(font)
    dlg.summary_label.setWordWrap(True)
    dlg.summary_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(dlg.summary_label)

    dlg.log_path_label = QLabel(f"Crash log saved to: {log_path}" if log_path is not None else "")
    dlg.log_path_label.setWordWrap(True)
    dlg.log_path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    layout.addWidget(dlg.log_path_label)

    dlg.details_box = QPlainTextEdit()
    dlg.details_box.setReadOnly(True)
    dlg.details_box.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
    dlg.details_box.setLineWrapMode(QPlainTextEdit.NoWrap)
    dlg.details_box.setPlainText(report)
    layout.addWidget(dlg.details_box, 1)

    dlg.privacy_label = QLabel(
        "Note: tracebacks may include local file paths; review before posting publicly."
    )
    dlg.privacy_label.setWordWrap(True)
    layout.addWidget(dlg.privacy_label)

    buttons = QHBoxLayout()
    dlg.copy_button = QPushButton("Copy Details")
    dlg.copy_path_button = QPushButton("Copy Log Path")
    dlg.copy_path_button.setEnabled(log_path is not None)
    dlg.continue_button = QPushButton("Continue")
    dlg.continue_button.setDefault(True)
    buttons.addWidget(dlg.copy_button)
    buttons.addWidget(dlg.copy_path_button)
    buttons.addStretch(1)
    buttons.addWidget(dlg.continue_button)
    layout.addLayout(buttons)

    def _copy(text: str, button) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is None:
            return
        clipboard.setText(text)
        button.setText("Copied!")

    dlg.copy_button.clicked.connect(lambda _checked=False: _copy(report, dlg.copy_button))
    dlg.copy_path_button.clicked.connect(
        lambda _checked=False: _copy(str(log_path), dlg.copy_path_button)
    )
    dlg.continue_button.clicked.connect(dlg.accept)
    return dlg


def _default_presenter(
    summary: str,
    report: str,
    log_path,
    parent,
    *,
    title: str = "Fijera — Unexpected Error",
) -> None:
    try:
        dlg = build_crash_dialog(summary, report, log_path, title=title, parent=parent)
    except RuntimeError:
        dlg = build_crash_dialog(summary, report, log_path, title=title, parent=None)
    dlg.exec()


# --------------------------------------------------------------------- dispatcher


@functools.lru_cache(maxsize=1)
def _crash_bridge_class():
    """Build the `QObject` subclass once, on first use with Qt loaded."""
    from PySide6.QtCore import QObject, Qt, Signal, Slot

    class _CrashBridge(QObject):
        crash_reported = Signal(str, str, str)

        def __init__(self, parent=None):
            super().__init__(parent)
            # QueuedConnection: never open a nested modal exec() inside a failing slot/paintEvent.
            self.crash_reported.connect(self._on_crash, Qt.ConnectionType.QueuedConnection)

        @Slot(str, str, str)
        def _on_crash(self, summary, report, log_path):
            _present_on_gui_thread(summary, report, log_path or None)

    return _CrashBridge


def _present_on_gui_thread(summary: str, report: str, log_path) -> None:
    global _dialog_open
    if _dialog_open or not _show_dialog:
        return
    with _lock:
        seen = _dialog_summary_counts.get(summary, 0)
        if seen >= MAX_DIALOGS_PER_SUMMARY:
            return
        _dialog_summary_counts[summary] = seen + 1
    _dialog_open = True
    try:
        presenter = _presenter or _default_presenter
        parent = _parent_ref() if _parent_ref is not None else None
        presenter(summary, report, Path(log_path) if log_path else None, parent)
    except Exception as exc:  # the dialog must never raise into Qt
        _echo_stderr(f"crash_log: could not show the crash dialog: {exc!r}")
    finally:
        _dialog_open = False


def _dispatch_dialog(summary: str, report: str, path: Path | None) -> None:
    """Marshal dialog presentation onto the GUI thread through the bridge signal."""
    if not _show_dialog or _bridge is None or _dialog_open:
        return
    try:
        _bridge.crash_reported.emit(summary, report, str(path) if path is not None else "")
    except RuntimeError:  # the C++ object is gone: teardown
        _echo_stderr("crash_log: crash dialog skipped (Qt object already deleted)")


def _summarize(text: str) -> str:
    last = ""
    for line in text.splitlines():
        if line.strip():
            last = line.strip()
    if len(last) > 300:
        last = last[:297] + "..."
    return f"An unexpected error occurred: {last}" if last else "An unexpected error occurred."


def _record(report_args: dict[str, Any], summary_text: str) -> str:
    """Count, format, write and present one report. Re-entrancy safe, never raises."""
    global _session_reports, _truncation_noted
    if getattr(_hook_local, "active", False):
        return ""
    _hook_local.active = True
    report = ""
    written: Path | None = None
    should_dispatch = False
    try:
        path = _log_path
        with _lock:
            if _session_reports >= MAX_SESSION_REPORTS:
                should_note = not _truncation_noted
                _truncation_noted = True
            else:
                _session_reports += 1
                should_note = None
        if should_note is not None:
            if should_note:
                note = (
                    f"Fijera crash log: more than {MAX_SESSION_REPORTS} reports this session; "
                    "further reports are not written.\n"
                )
                write_crash_report(note, path)
            return report
        report = format_crash_report(log_path=path, **report_args)
        written = write_crash_report(report, path)
        should_dispatch = True
    except Exception as exc:
        _echo_stderr(f"crash_log: reporting failed: {exc!r}")
    finally:
        # Clear thread-local guard BEFORE dispatching the dialog so concurrent errors
        # while a modal dialog is open are still logged to disk.
        _hook_local.active = False
    if should_dispatch:
        _dispatch_dialog(_summarize(summary_text), report, written)
    return report


# -------------------------------------------------------------------- public API


def is_installed() -> bool:
    return _installed


def set_parent(parent) -> None:
    """Parent widget for future dialogs; held weakly."""
    global _parent_ref
    if parent is None:
        _parent_ref = None
        return
    try:
        _parent_ref = weakref.ref(parent)
    except TypeError:
        _parent_ref = lambda: parent  # noqa: E731


def report_exception(
    exc_type,
    exc_value,
    exc_tb,
    *,
    source: str = "exception",
    command: str | None = None,
    thread_name: str | None = None,
) -> str:
    """Log (and present) one exception. Returns the report text, `""` if suppressed."""
    text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    return _record(
        {
            "source": source,
            "traceback_text": text,
            "command": command,
            "thread_name": thread_name,
        },
        text,
    )


def report_logged_exception(text: str, *, source: str = "command", command: str | None = None) -> str:
    """Log (and present) an exception already rendered as text, e.g. by `MainWindow._log`."""
    return _record({"source": source, "traceback_text": text, "command": command}, text)


def present_previous_fault(text: str, archived_path: Path, *, parent=None) -> None:
    """Tell the user the last run ended in a native crash. GUI thread only."""
    global _dialog_open
    if _dialog_open:
        return
    summary = "Fijera did not shut down cleanly last time: it hit a native crash."
    report = f"{text.rstrip()}\n"
    _dialog_open = True
    try:
        if _presenter is not None:
            _presenter(summary, report, Path(archived_path), parent)
        else:
            _default_presenter(
                summary,
                report,
                Path(archived_path),
                parent,
                title="Fijera — Previous Native Crash Detected",
            )
    except Exception as exc:
        _echo_stderr(f"crash_log: could not show the previous-fault dialog: {exc!r}")
    finally:
        _dialog_open = False


def _excepthook(exc_type, exc_value, exc_tb) -> None:
    if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
        if _prev_excepthook is not None:
            _prev_excepthook(exc_type, exc_value, exc_tb)
        return
    report_exception(exc_type, exc_value, exc_tb, source="sys.excepthook")


def _thread_excepthook(args) -> None:
    if args.exc_type is SystemExit:
        return
    name = args.thread.name if args.thread is not None else None
    report_exception(
        args.exc_type, args.exc_value, args.exc_traceback, source="threading.excepthook",
        thread_name=name,
    )


def install(
    *,
    app=None,
    parent=None,
    log_path: Path | None = None,
    native_log_path: Path | None = None,
    show_dialog: bool = True,
    enable_faulthandler: bool = True,
    dialog_presenter=None,
) -> Path:
    """Hook `sys.excepthook`, `threading.excepthook` and `faulthandler`. Never makes a `QApplication`."""
    global _installed, _log_path, _bridge, _presenter, _show_dialog, _session_reports
    global _truncation_noted, _prev_excepthook, _prev_thread_hook, _our_excepthook
    global _our_thread_hook, _atexit_registered, _dialog_open
    if _installed:
        uninstall()
    path = Path(log_path) if log_path is not None else default_crash_log_path()
    _log_path = path
    _presenter = dialog_presenter
    _show_dialog = show_dialog
    _session_reports = 0
    _dialog_summary_counts.clear()
    _truncation_noted = False
    _dialog_open = False
    _hook_local.active = False
    set_parent(parent)

    _bridge = None
    if show_dialog:
        try:
            if app is None:
                from PySide6.QtWidgets import QApplication

                app = QApplication.instance()
            if app is not None:
                _bridge = _crash_bridge_class()(app)
        except Exception as exc:
            _echo_stderr(f"crash_log: dialog bridge unavailable: {exc!r}")

    _prev_excepthook = sys.excepthook
    _our_excepthook = _excepthook
    sys.excepthook = _excepthook
    _prev_thread_hook = threading.excepthook
    _our_thread_hook = _thread_excepthook
    threading.excepthook = _thread_excepthook

    if enable_faulthandler:
        enable_fault_handler(
            Path(native_log_path) if native_log_path is not None else native_fault_log_path(path)
        )
    if not _atexit_registered:
        atexit.register(disable_fault_handler)
        _atexit_registered = True
    _installed = True
    return path


def uninstall() -> None:
    global _installed, _bridge, _presenter, _parent_ref, _prev_excepthook, _prev_thread_hook
    global _our_excepthook, _our_thread_hook
    if sys.excepthook is _our_excepthook and _prev_excepthook is not None:
        sys.excepthook = _prev_excepthook
    if threading.excepthook is _our_thread_hook and _prev_thread_hook is not None:
        threading.excepthook = _prev_thread_hook
    _prev_excepthook = _prev_thread_hook = _our_excepthook = _our_thread_hook = None
    disable_fault_handler()
    bridge, _bridge = _bridge, None
    if bridge is not None:
        try:
            bridge.deleteLater()
        except RuntimeError:
            pass
    _presenter = None
    _parent_ref = None
    _dialog_summary_counts.clear()
    _installed = False
