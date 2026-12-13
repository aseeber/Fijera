"""Tests for `Executer.runCommand` / `Executer.openRecent` (`Executer.java:161-162, 242-252`)."""
from __future__ import annotations

import numpy as np
import pytest
import tifffile

from pyfiji.ij1 import (
    editor,
    executer,
    image_plus,
    macro,
    menus,
    open_dialog,
    prefs,
    text_window,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor
from pyfiji.ui.text_window import TextWindow


def _load_recent_paths(tmp_path, paths):
    """Populate `menus.open_recent_menu()` from a synthetic prefs file in `tmp_path`."""
    prefs_file = tmp_path / "recent_prefs.txt"
    lines = []
    for i, path in enumerate(paths):
        escaped = str(path).replace("\\", "\\\\").replace(":", "\\:")
        lines.append(f"recent{i:02d}={escaped}")
    prefs_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    prefs.reset()
    prefs.load(prefs_file)
    menus.menu_bar()


@pytest.fixture(autouse=True)
def _clean_state(app):
    """Isolate headless listeners, WindowManager, menus, prefs, and IJ statics."""
    saved_editor_listener = editor.show_listener
    saved_file_listener = text_window.file_show_listener
    saved_image_listener = image_plus.show_listener
    WindowManager.reset()
    editor.reset()
    open_dialog.reset()
    macro.reset()
    prefs.reset()
    menus.reset_menu_bar()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.get_error_message()
    try:
        yield
    finally:
        editor.show_listener = saved_editor_listener
        text_window.file_show_listener = saved_file_listener
        image_plus.show_listener = saved_image_listener
        WindowManager.reset()
        editor.reset()
        open_dialog.reset()
        macro.reset()
        prefs.reset()
        menus.reset_menu_bar()
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.get_error_message()


@pytest.fixture
def headless(app):
    """Install headless-safe recording listeners (never call `.show()` on Qt widgets)."""
    state = {
        "images": [],
        "editors": [],
        "text_windows": [],
    }

    def on_image(imp):
        state["images"].append(imp)
        WindowManager.set_current_image(imp)

    def on_editor(rows, columns, font_size, options):
        win = Editor(rows, columns, font_size, options)
        state["editors"].append(win)
        return win

    def on_file_window(path, width, height):
        win = TextWindow.from_file(path, width, height)
        state["text_windows"].append(win)
        return win

    image_plus.show_listener = on_image
    editor.show_listener = on_editor
    text_window.file_show_listener = on_file_window
    try:
        yield state
    finally:
        for win in state["editors"]:
            win.close()
        for win in state["text_windows"]:
            if win is not None:
                win.close()
        image_plus.show_listener = None
        editor.show_listener = None
        text_window.file_show_listener = None
        WindowManager.reset()


def test_recent_tiff_opened_via_executer_run(tmp_path, headless):
    tif_file = tmp_path / "recent_sample.tif"
    pixels = np.arange(64, dtype=np.uint8).reshape(8, 8)
    tifffile.imwrite(str(tif_file), pixels, imagej=True)
    _load_recent_paths(tmp_path, [tif_file])

    assert menus.menu_rows("File > Open Recent") == [str(tif_file)]
    assert executer.is_recent_path(str(tif_file))

    result = executer.run(str(tif_file))

    assert result is None
    assert len(headless["images"]) == 1
    assert headless["editors"] == []
    imp = WindowManager.current_image
    assert imp is headless["images"][0]
    assert imp.title == "recent_sample.tif"
    assert (imp.width, imp.height, imp.bit_depth()) == (8, 8, 8)
    assert np.array_equal(imp.plane(), pixels)


def test_recent_tiff_opened_via_executer_instance(tmp_path, headless):
    tif_file = tmp_path / "recent_direct.tif"
    pixels = np.full((6, 6), 42, dtype=np.uint8)
    tifffile.imwrite(str(tif_file), pixels, imagej=True)
    _load_recent_paths(tmp_path, [tif_file])

    result = executer.Executer(str(tif_file)).run()

    assert result is None
    assert len(headless["images"]) == 1
    imp = headless["images"][0]
    assert imp.title == "recent_direct.tif"
    assert np.array_equal(imp.plane(), pixels)


def test_recent_python_script_opens_in_editor_before_example_rung(tmp_path, headless):
    """A recent `.py` file matches both `open_recent` and `is_example`; rung 3 wins."""
    py_file = tmp_path / "recent_script.py"
    py_file.write_text("print('hello recent')\n", encoding="utf-8")
    _load_recent_paths(tmp_path, [py_file])

    assert executer.is_example(str(py_file))
    assert executer.is_recent_path(str(py_file))

    result = executer.run(str(py_file))

    assert result is None
    assert headless["images"] == []
    assert len(headless["editors"]) == 1
    ed = headless["editors"][0]
    assert ed.get_title() == "recent_script.py"
    assert "recent_script.py" in WindowManager.get_non_image_titles()
    assert ed.language == "Python"
    assert ed.get_text() == "print('hello recent')\n"


def test_recent_txt_file_opens_in_editor(tmp_path, headless):
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("recent notes line\n", encoding="utf-8")
    _load_recent_paths(tmp_path, [txt_file])

    result = executer.run(str(txt_file))

    assert result is None
    assert headless["images"] == []
    assert len(headless["editors"]) == 1
    ed = headless["editors"][0]
    assert ed.get_title() == "notes.txt"
    assert "notes.txt" in WindowManager.get_non_image_titles()
    assert ed.get_text() == "recent notes line\n"


def test_recent_tilde_path_expands_home_dir(tmp_path, headless, monkeypatch):
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    tif_file = fake_home / "home_recent.tif"
    pixels = np.arange(16, dtype=np.uint8).reshape(4, 4)
    tifffile.imwrite(str(tif_file), pixels, imagej=True)

    monkeypatch.setenv("USERPROFILE", str(fake_home))
    monkeypatch.setenv("HOME", str(fake_home))
    tilde_cmd = "~/home_recent.tif"
    _load_recent_paths(tmp_path, [tilde_cmd])

    assert executer.open_recent(tilde_cmd) is True
    assert len(headless["images"]) == 1
    imp = headless["images"][0]
    assert imp.title == "home_recent.tif"
    assert np.array_equal(imp.plane(), pixels)


def test_recent_missing_file_reports_ij_error_and_returns_handled(tmp_path, headless):
    missing = tmp_path / "gone.tif"
    _load_recent_paths(tmp_path, [missing])

    assert executer.open_recent(str(missing)) is True
    assert headless["images"] == []
    assert headless["editors"] == []
    err = IJ.get_error_message()
    assert err is not None
    assert "File not found:" in err
    assert "gone.tif" in err


def test_recent_missing_long_path_uses_basename_in_error(tmp_path, headless):
    deep = tmp_path / ("a" * 30) / ("b" * 30) / "missing_long.tif"
    assert len(str(deep)) > 64
    _load_recent_paths(tmp_path, [deep])

    assert executer.run(str(deep)) is None
    err = IJ.get_error_message()
    assert err == "File not found: \nmissing_long.tif"


def test_non_recent_commands_fall_through_unchanged(tmp_path, headless):
    tif_file = tmp_path / "only_recent.tif"
    tifffile.imwrite(str(tif_file), np.zeros((4, 4), dtype=np.uint8), imagej=True)
    _load_recent_paths(tmp_path, [tif_file])

    assert executer.open_recent(str(tmp_path / "other.tif")) is False
    assert executer.Executer("zznosuchcommandzz").run() is None
    assert IJ.logs == ['<<error>> Unrecognized command: "zznosuchcommandzz"']
    IJ.logs.clear()

    with pytest.raises(NotTranscribed, match=executer.LADDER_GAPS["example"]):
        executer.Executer("Sphere.js").run()

    executer.else_branch("print(1);", repeating=True)
    assert IJ.logs == ["1"]


def test_open_recent_returns_false_when_menu_not_built():
    assert menus.open_recent_menu() is None
    assert executer.open_recent("C:\\fixture\\anything.tif") is False


def test_remaining_ladder_gaps_intact():
    assert set(executer.LADDER_GAPS) == {"macro", "example"}
    assert "recent" not in executer.LADDER_GAPS
    assert "lut" not in executer.LADDER_GAPS
    assert "repeat" not in executer.LADDER_GAPS
