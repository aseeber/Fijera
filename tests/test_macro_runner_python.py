"""Tests for `Macro_Runner.run_python` and `.py` execution via `Plugins > Macros > Run...`."""
from __future__ import annotations

import os

import numpy as np
import pytest

from pyfiji.ij1 import executer, open_dialog, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.interpreter import MacroCanceled
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolated():
    """Reset shared IJ1 and OpenDialog statics before and after each test."""
    saved_file_path = Macro_Runner.file_path
    saved_listener = open_dialog.show_listener
    saved_logs = list(IJ.logs)
    saved_statuses = list(IJ.statuses)
    saved_progress = list(IJ.progress)

    Macro_Runner.file_path = None
    open_dialog.reset()
    prefs.reset()
    WindowManager.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.progress.clear()
    executer.set_as_repeat_command(None)
    try:
        yield
    finally:
        Macro_Runner.file_path = saved_file_path
        open_dialog.show_listener = saved_listener
        open_dialog.reset()
        prefs.reset()
        WindowManager.reset()
        IJ.logs[:] = saved_logs
        IJ.statuses[:] = saved_statuses
        IJ.progress[:] = saved_progress
        executer.set_as_repeat_command(None)


def test_plugins_macros_run_executes_python_file_with_options(tmp_path):
    """`Plugins > Macros > Run...` with `path=[...]` runs a `.py` file in-process."""
    script = tmp_path / "hello.py"
    script.write_text(
        "from pyfiji.ij1.ij import IJ\nIJ.log('hello from python')\n",
        encoding="utf-8",
    )

    executer.run_with_options("Run...", f"path=[{script}]")

    assert "hello from python" in IJ.logs
    assert Macro_Runner.file_path == str(script)
    assert open_dialog.get_last_name() == script.name


def test_run_python_namespace_and_get_argument(tmp_path):
    """`run_python` exposes `__name__`, `__file__`, and `getArgument()` (empty when None)."""
    script = tmp_path / "env_probe.py"
    script.write_text(
        "def _read_arg():\n"
        "    return getArgument()\n"
        "result = f'{_read_arg()}|{__name__}|{__file__}'\n",
        encoding="utf-8",
    )

    out_with_arg = Macro_Runner().run_macro_file(str(script), "alpha=1")
    assert out_with_arg == f"alpha=1|__main__|{script}"

    out_with_none = Macro_Runner().run_macro_file(str(script), None)
    assert out_with_none == f"|__main__|{script}"

    Macro_Runner.file_path = None
    direct_none = Macro_Runner.run_python(
        "result = f'{getArgument()!r}|{__name__}|{__file__}'"
    )
    assert direct_none == "''|__main__|<pyfiji-script>"

    via_instance = Macro_Runner().run_python("result = getArgument()", "via-instance")
    assert via_instance == "via-instance"


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("result = 123\n", "123"),
        ("result = 0\n", "0"),
        ("result = ''\n", ""),
        ("result = None\n", None),
        ("x = 42\n", None),
    ],
)
def test_run_python_return_value_contract(body, expected):
    """`run_python` returns `str(result)` when `result` is non-None, else `None`."""
    assert Macro_Runner.run_python(body) == expected


def test_run_python_propagates_not_transcribed(tmp_path):
    """`NotTranscribed` escapes `run_python` and `Executer.run` unchanged."""
    with pytest.raises(NotTranscribed, match="missing feature"):
        Macro_Runner.run_python(
            "from pyfiji.ij1.shortfall import NotTranscribed\n"
            "raise NotTranscribed('missing feature')\n"
        )

    script = tmp_path / "shortfall.py"
    script.write_text(
        "from pyfiji.ij1.shortfall import NotTranscribed\n"
        "raise NotTranscribed('missing arm')\n",
        encoding="utf-8",
    )
    with pytest.raises(NotTranscribed, match="missing arm"):
        executer.run_with_options("Run...", f"path=[{script}]")


def test_run_python_macro_canceled_cleans_up_and_unlocks_current_image(tmp_path):
    """`MacroCanceled` unlocks the current image, clears status/progress, and returns '[aborted]'."""
    imp = ImagePlus.from_array("t", np.zeros((1, 4, 4), dtype=np.uint8))
    WindowManager.set_current_image(imp)
    assert imp.lock() is True
    assert imp.locked

    IJ.show_status("running")
    IJ.show_progress(0.5)

    script = tmp_path / "cancel.py"
    script.write_text(
        "from pyfiji.ij1.interpreter import MacroCanceled\n"
        "raise MacroCanceled()\n",
        encoding="utf-8",
    )

    rtn = Macro_Runner().run_macro_file(str(script), None)
    assert rtn == "[aborted]"
    assert not imp.locked
    assert IJ.statuses[-1] == ""
    assert IJ.progress[-1] == 1.0

    # Also verify direct `run_python` call handles MacroCanceled identically.
    assert imp.lock() is True
    assert Macro_Runner.run_python(
        "from pyfiji.ij1.interpreter import MacroCanceled\n"
        "raise MacroCanceled()\n"
    ) == "[aborted]"
    assert not imp.locked


@pytest.mark.parametrize(
    ("code", "exc_type"),
    [
        ("raise ValueError('bad value')\n", ValueError),
        ("def broken(:\n", SyntaxError),
        ("unknown_symbol + 1\n", NameError),
    ],
)
def test_run_python_propagates_ordinary_exceptions(code, exc_type):
    """Ordinary Python exceptions propagate directly out of `run_python`."""
    with pytest.raises(exc_type):
        Macro_Runner.run_python(code)


def test_executer_recovers_and_logs_traceback_on_python_error(tmp_path):
    """Through `Executer.run()` and `executer.do_command`, Python errors log and unlock."""
    script = tmp_path / "boom.py"
    script.write_text("raise ValueError('boom')\n", encoding="utf-8")

    imp = ImagePlus.from_array("t", np.zeros((1, 4, 4), dtype=np.uint8))
    WindowManager.set_current_image(imp)
    assert imp.lock() is True

    open_dialog.show_listener = lambda title, p, name: (
        str(tmp_path) + os.sep,
        script.name,
    )

    # Synchronous Executer path
    executer.Executer("Run...").run()
    assert not imp.locked
    assert IJ.statuses[-1] == ""
    assert IJ.progress[-1] == 1.0
    assert any("Exception\n \n" in entry and "ValueError: boom" in entry
               for entry in IJ.logs)

    # Threaded menu-click path (`executer.do_command`)
    IJ.logs.clear()
    assert imp.lock() is True
    thread = executer.do_command("Run...")
    thread.join(timeout=5.0)
    assert not thread.is_alive()
    assert not imp.locked
    assert any("Exception\n \n" in entry and "ValueError: boom" in entry
               for entry in IJ.logs)


@pytest.mark.parametrize(
    ("suffix", "expected_engine"),
    [
        (".js", "Macro_Runner.runJavaScript"),
        (".bsh", "Macro_Runner.runBeanShell"),
    ],
)
def test_other_script_engines_still_refuse(tmp_path, suffix, expected_engine):
    """`.js` and `.bsh` scripts still raise `NotTranscribed` naming their ij1 engine."""
    script = tmp_path / f"probe{suffix}"
    script.write_text("// stub\n", encoding="utf-8")

    with pytest.raises(NotTranscribed, match=expected_engine):
        Macro_Runner().run_macro_file(str(script), None)

    with pytest.raises(NotTranscribed, match=expected_engine):
        executer.run_with_options("Run...", f"path=[{script}]")
