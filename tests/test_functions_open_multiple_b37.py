"""Tests for Brief B37-5: `Functions.do_file` cleanup, `is("caps lock")`, and `open_dialog.open_multiple`."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import types

import numpy as np
import pytest

from pyfiji.ij1 import commands, functions, image_plus, macro, open_dialog, prefs
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.functions import Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.program import Program
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import command_thread, open_dialog as open_dialog_ui


@pytest.fixture(autouse=True)
def _isolate_b37_state():
    saved_caps = functions.caps_lock_listener
    saved_show = open_dialog.show_listener
    saved_multi = open_dialog.open_multiple_listener
    saved_img_show = image_plus.show_listener
    saved_opts = prefs.get(prefs.OPTIONS)
    saved_macro_running = IJ.macro_running()

    functions.caps_lock_listener = None
    open_dialog.show_listener = None
    open_dialog.open_multiple_listener = None
    open_dialog.reset()
    WindowManager.reset()
    macro.reset()
    IJ.set_macro_running(False)
    yield
    open_dialog_ui.uninstall()
    functions.caps_lock_listener = saved_caps
    open_dialog.show_listener = saved_show
    open_dialog.open_multiple_listener = saved_multi
    image_plus.show_listener = saved_img_show
    prefs.set(prefs.OPTIONS, saved_opts)
    open_dialog.reset()
    WindowManager.reset()
    macro.reset()
    IJ.set_macro_running(saved_macro_running)


def _write_tif(path: pathlib.Path, value: int) -> pathlib.Path:
    arr = np.full((1, 4, 4), value, dtype=np.uint8)
    imp = ImagePlus(path.name, arr, GRAY8)
    FileSaver(imp).save_as_tiff(str(path))
    return path


# ---------------------------------------------------------------------------
# 1. Functions.do_file cleanup & preserved guardrails
# ---------------------------------------------------------------------------


def test_do_file_absent_constants_preserved_and_unrecognized_errors():
    assert Functions.FILE_MEMBERS_ABSENT == ()
    assert Functions.FILE_PREFIXES_ABSENT == ()
    assert Functions.FILE_MEMBERS_ABSENT2 == ()
    assert Functions.FILE_PREFIXES_ABSENT2 == ()
    assert Functions.FILE_ABSENT_COUNT == 0

    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('x = File.doesNotExist("a");', None)
    assert "Unrecognized File function doesNotExist" in caught.value.message


def test_functions_refuse_and_open_dialog_j_open_preserved():
    func = Functions(Interpreter(), Program())
    with pytest.raises(NotTranscribed):
        func._refuse(999999, "a built-in statement")

    with pytest.raises(NotTranscribed, match=r"OpenDialog.java:94-102"):
        open_dialog.j_open("Open", None, None)


# ---------------------------------------------------------------------------
# 2. is("caps lock")
# ---------------------------------------------------------------------------


def test_is_caps_lock_via_listener_seam():
    functions.caps_lock_listener = lambda: True
    interp = Interpreter()
    interp.run_with_argument('a = is("caps lock"); b = is("CAPS");', None)
    assert interp.get_variable2("a") == 1.0
    assert interp.get_variable2("b") == 1.0

    functions.caps_lock_listener = lambda: False
    interp2 = Interpreter()
    interp2.run_with_argument('a = is("caps lock");', None)
    assert interp2.get_variable2("a") == 0.0


def test_is_caps_lock_win32_ctypes_and_non_windows(monkeypatch):
    functions.caps_lock_listener = None

    class _FakeUser32:
        def __init__(self, state):
            self.state = state

        def GetKeyState(self, vk):
            assert vk == 0x14
            return self.state

    fake_ctypes = types.SimpleNamespace(
        windll=types.SimpleNamespace(user32=_FakeUser32(0x0001))
    )
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "ctypes", fake_ctypes)
    interp = Interpreter()
    interp.run_with_argument('v = is("caps lock");', None)
    assert interp.get_variable2("v") == 1.0

    fake_ctypes.windll.user32 = _FakeUser32(0x0000)
    interp2 = Interpreter()
    interp2.run_with_argument('v = is("caps lock");', None)
    assert interp2.get_variable2("v") == 0.0

    # Exception inside GetKeyState falls back to 0.0 (Functions.java:4912).
    def _boom(_vk):
        raise OSError("no user32")

    fake_ctypes.windll.user32 = types.SimpleNamespace(GetKeyState=_boom)
    interp3 = Interpreter()
    interp3.run_with_argument('v = is("caps lock");', None)
    assert interp3.get_variable2("v") == 0.0

    # Non-Windows returns 0.0.
    monkeypatch.setattr(sys, "platform", "linux")
    interp4 = Interpreter()
    interp4.run_with_argument('v = is("caps lock");', None)
    assert interp4.get_variable2("v") == 0.0


def test_is_caps_lock_default_headless_no_not_transcribed():
    functions.caps_lock_listener = None
    interp = Interpreter()
    interp.run_with_argument('v = is("caps lock");', None)
    assert interp.get_variable2("v") in (0.0, 1.0)


# ---------------------------------------------------------------------------
# 3. open_dialog.open_multiple & ui/open_dialog
# ---------------------------------------------------------------------------


def test_open_multiple_headless_without_listener_returns_empty():
    open_dialog.open_multiple_listener = None
    assert open_dialog.open_multiple() == []
    assert WindowManager.images == ()


def test_open_multiple_cancel_preserves_state(tmp_path):
    open_dialog.set_default_directory(str(tmp_path))
    open_dialog.set_last_directory("C:\\prev\\")
    open_dialog.set_last_name("prev.tif")

    calls = []

    def _cancel(title, default_dir):
        calls.append((title, default_dir))
        return []

    open_dialog.open_multiple_listener = _cancel
    assert open_dialog.open_multiple(title="Select Images") == []
    assert calls == [("Select Images", str(tmp_path) + os.sep)]
    assert open_dialog.get_default_directory() == str(tmp_path) + os.sep
    assert open_dialog.get_last_directory() == "C:\\prev\\"
    assert open_dialog.get_last_name() == "prev.tif"
    assert WindowManager.images == ()


def test_open_multiple_opens_files_and_updates_statics(tmp_path):
    f1 = _write_tif(tmp_path / "one.tif", 11)
    f2 = _write_tif(tmp_path / "two.tif", 22)

    shown = []
    image_plus.show_listener = lambda imp: (shown.append(imp), WindowManager.set_current_image(imp))[1]

    calls = []

    def _pick(title, default_dir):
        calls.append((title, default_dir))
        return [str(f1), str(f2)]

    open_dialog.open_multiple_listener = _pick
    opened = open_dialog.open_multiple(default_dir=str(tmp_path), title="Pick Many")

    assert calls == [("Pick Many", str(tmp_path))]
    assert len(opened) == 2
    assert [imp.title for imp in opened] == ["one.tif", "two.tif"]
    assert [imp.title for imp in shown] == ["one.tif", "two.tif"]
    assert WindowManager.current_image is opened[-1]
    assert open_dialog.get_default_directory() == str(tmp_path) + os.sep
    assert open_dialog.get_last_directory() == str(tmp_path) + os.sep
    assert open_dialog.get_last_name() == "two.tif"


def test_commands_open_reaches_open_multiple_when_jfilechooser_enabled(tmp_path):
    f1 = _write_tif(tmp_path / "a.tif", 5)
    f2 = _write_tif(tmp_path / "b.tif", 9)

    image_plus.show_listener = lambda imp: WindowManager.set_current_image(imp)
    open_dialog.open_multiple_listener = lambda title, d: [str(f1), str(f2)]

    prefs.set(prefs.OPTIONS, prefs.get(prefs.OPTIONS) | prefs.JFILE_CHOOSER_BIT.mask)
    IJ.set_macro_running(False)
    commands.Commands().run("open")

    assert [imp.title for imp in WindowManager.images] == ["a.tif", "b.tif"]


def test_ui_open_dialog_install_uninstall_and_headless_safe(monkeypatch, tmp_path):
    # Without QApplication running, run_open_multiple is headless-safe and returns [].
    if open_dialog_ui.QApplication.instance() is None:
        assert open_dialog_ui.run_open_multiple("Open...", str(tmp_path)) == []

    # Monkeypatching QFileDialog.getOpenFileNames works and normalises slashes.
    seen_qfd = []

    def _fake_get_open_file_names(parent, title, start):
        seen_qfd.append((parent, title, start))
        return ([str(tmp_path / "x.tif").replace("\\", "/")], "All Files (*)")

    monkeypatch.setattr(open_dialog_ui.QFileDialog, "getOpenFileNames", staticmethod(_fake_get_open_file_names))
    res = open_dialog_ui.run_open_multiple("Choose", str(tmp_path))
    assert seen_qfd == [(None, "Choose", str(tmp_path))]
    assert res == [str(tmp_path / "x.tif")]

    # install() wires both listeners and uninstall() cleans them up.
    open_dialog_ui.install(None)
    assert open_dialog.show_listener is open_dialog_ui._show
    assert open_dialog.open_multiple_listener is open_dialog_ui._marshal_open_multiple

    # End-to-end through Marshal + _open + run_open_multiple -> open_multiple.
    f1 = _write_tif(tmp_path / "m1.tif", 3)
    f2 = _write_tif(tmp_path / "m2.tif", 7)
    image_plus.show_listener = lambda imp: WindowManager.set_current_image(imp)
    monkeypatch.setattr(
        open_dialog_ui,
        "run_open_multiple",
        lambda title, default_dir: [str(f1).replace("\\", "/"), str(f2).replace("\\", "/")],
    )
    opened = open_dialog.open_multiple(default_dir=str(tmp_path))
    assert [imp.title for imp in opened] == ["m1.tif", "m2.tif"]
    assert open_dialog.get_last_directory().endswith(os.sep)
    if os.sep == "\\":
        assert "/" not in open_dialog.get_last_directory()

    open_dialog_ui.uninstall()
    assert open_dialog.show_listener is None
    assert open_dialog.open_multiple_listener is None
    assert open_dialog_ui._connected_to is None
    # Re-install so session Marshal tests stay happy if needed, then uninstall in fixture.
    assert command_thread.marshal() is not None


def test_pyside6_not_imported_for_ij1_paths():
    root = pathlib.Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    code = (
        "import sys\n"
        "from pyfiji.ij1 import functions, open_dialog\n"
        "from pyfiji.ij1.interpreter import Interpreter\n"
        "functions.caps_lock_listener = lambda: True\n"
        "i = Interpreter()\n"
        "i.run_with_argument('v = is(\"caps lock\");', None)\n"
        "assert i.get_variable2('v') == 1.0\n"
        "assert open_dialog.open_multiple() == []\n"
        "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]\n"
        "print('OK')\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, check=True, env=env,
    )
    assert res.stdout.strip() == "OK"
