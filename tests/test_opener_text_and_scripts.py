"""Tests for `Opener.open(String)` text and script routing (`Opener.java:100-144`, `Editor.java:129-131`)."""
from __future__ import annotations

import numpy as np
import pytest
import tifffile

from pyfiji.ij1 import editor, executer, image_plus, macro, open_dialog, opener, text_window
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor
from pyfiji.ui.text_window import TextWindow


@pytest.fixture(autouse=True)
def _clean_state(app):
    """Isolate listeners, WindowManager, macro options, and editor/dialog statics."""
    saved_editor_listener = editor.show_listener
    saved_file_listener = text_window.file_show_listener
    saved_image_listener = image_plus.show_listener
    WindowManager.reset()
    editor.reset()
    open_dialog.reset()
    macro.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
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
        IJ.logs.clear()
        IJ.statuses.clear()


@pytest.fixture
def windows(app):
    """Install headless-safe recording listeners on `Editor` and `TextWindow` (never `.show()`)."""
    state = {
        "editors": [],
        "editor_calls": [],
        "text_windows": [],
        "file_window_calls": [],
    }

    def on_editor(rows, columns, font_size, options):
        state["editor_calls"].append((rows, columns, font_size, options))
        win = Editor(rows, columns, font_size, options)
        state["editors"].append(win)
        return win

    def on_file_window(path, width, height):
        state["file_window_calls"].append((path, width, height))
        win = TextWindow.from_file(path, width, height)
        state["text_windows"].append(win)
        return win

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
        editor.show_listener = None
        text_window.file_show_listener = None
        WindowManager.reset()


def test_open_python_script_via_executer_opens_editor(tmp_path, windows):
    py_file = tmp_path / "hello.py"
    py_file.write_text("print(1)\n", encoding="utf-8")

    executer.run_with_options("Open...", f"path=[{py_file}]")

    assert len(windows["editors"]) == 1
    assert windows["file_window_calls"] == []
    assert windows["editor_calls"] == [
        (24, 80, 0, editor.MENU_BAR | editor.RUN_BAR),
    ]
    ed = windows["editors"][0]
    assert "hello.py" in WindowManager.get_non_image_titles()
    assert ed.get_title() == "hello.py"
    assert ed.language == "Python"
    assert ed.run_bar is True
    assert ed.install_button is False
    assert ed.get_text() == "print(1)\n"
    assert ed.path == str(py_file)
    assert ed.menus == ["File", "Edit", "Font", "Examples", "Macros"]


def test_opener_open_returns_none_and_sets_status_for_script(tmp_path, windows):
    py_file = tmp_path / "run_me.py"
    py_file.write_text("x = 2\n", encoding="utf-8")

    result = opener.open(str(py_file))

    assert result is None
    assert IJ.statuses[-1] == "Opening: " + str(py_file)
    assert "run_me.py" in WindowManager.get_non_image_titles()


@pytest.mark.parametrize(
    "filename,content,run_bar,install_button,language,expected_menus",
    [
        (
            "macro.ijm",
            'run("Clear");\n',
            True,
            True,
            "Macro",
            ["File", "Edit", "Font", "Examples", "Macros", "Debug"],
        ),
        (
            "readme.txt",
            "plain text notes\n",
            False,
            False,
            None,
            ["File", "Edit", "Font", "Examples", "Macros", "Debug"],
        ),
        (
            "My_Plugin.java",
            "public class My_Plugin {}\n",
            False,
            False,
            None,
            ["File", "Edit", "Font", "Examples", "File/Compile and Run"],
        ),
        (
            "script.js",
            "print(42);\n",
            True,
            False,
            "JavaScript",
            ["File", "Edit", "Font", "Examples", "Macros"],
        ),
        (
            "script.bsh",
            "print(42);\n",
            True,
            False,
            "BeanShell",
            ["File", "Edit", "Font", "Examples", "Macros"],
        ),
        (
            "notes",
            "hello from extensionless notes\n",
            False,
            False,
            None,
            ["File", "Edit", "Font", "Examples", "Macros", "Debug"],
        ),
    ],
)
def test_open_text_and_script_types_route_to_editor(
    tmp_path, windows, filename, content, run_bar, install_button, language, expected_menus
):
    target = tmp_path / filename
    target.write_text(content, encoding="utf-8")
    if filename == "notes":
        assert opener.get_file_type(target) == opener.TEXT

    executer.run_with_options("Open...", f"path=[{target}]")

    assert len(windows["editors"]) == 1
    assert windows["file_window_calls"] == []
    ed = windows["editors"][0]
    assert ed.get_title() == filename
    assert filename in WindowManager.get_non_image_titles()
    assert ed.run_bar is run_bar
    assert ed.install_button is install_button
    assert ed.language == language
    assert ed.menus == expected_menus
    assert ed.get_text() == content


def test_txt_bypasses_open_image_even_when_bytes_match_image_magic(tmp_path, windows):
    """`Opener.java:101-102` forces `JAVA_OR_TEXT` for `.txt` before `openImage` sniffs bytes."""
    fake_txt = tmp_path / "looks_like_pgm.txt"
    fake_txt.write_text("P5\n3 2\n255\nabcdef", encoding="utf-8")
    assert opener.get_file_type(fake_txt) == opener.PGM

    executer.run_with_options("Open...", f"path=[{fake_txt}]")

    assert len(windows["editors"]) == 1
    assert WindowManager.images == ()
    ed = windows["editors"][0]
    assert ed.get_title() == "looks_like_pgm.txt"
    assert ed.get_text() == "P5\n3 2\n255\nabcdef\n"


def test_below_max_editor_size_opens_in_editor(tmp_path, windows):
    assert opener.MAX_EDITOR_SIZE == 250000
    boundary_minus_one = tmp_path / "almost.txt"
    boundary_minus_one.write_bytes(b"a" * (opener.MAX_EDITOR_SIZE - 1))

    opener.open(str(boundary_minus_one))

    assert len(windows["editors"]) == 1
    assert windows["file_window_calls"] == []
    assert windows["editors"][0].get_title() == "almost.txt"


@pytest.mark.parametrize("filename", ["big.txt", "big.py"])
@pytest.mark.parametrize("extra", [0, 1])
def test_at_or_above_max_editor_size_routes_to_text_window(tmp_path, windows, filename, extra):
    big_file = tmp_path / filename
    big_file.write_bytes(b"x" * (opener.MAX_EDITOR_SIZE + extra))

    executer.run_with_options("Open...", f"path=[{big_file}]")

    assert windows["editors"] == []
    assert windows["file_window_calls"] == [(str(big_file), 400, 450)]
    assert filename in WindowManager.get_non_image_titles()
    assert len(windows["text_windows"]) == 1
    assert windows["text_windows"][0].get_title() == filename


def test_alt_key_down_routes_small_script_to_text_window(tmp_path, windows, monkeypatch):
    py_file = tmp_path / "hello.py"
    py_file.write_text("print(1)\n", encoding="utf-8")
    monkeypatch.setattr(type(IJ), "alt_key_down", lambda self: True)

    executer.run_with_options("Open...", f"path=[{py_file}]")

    assert windows["editors"] == []
    assert windows["file_window_calls"] == [(str(py_file), 400, 450)]
    assert "hello.py" in WindowManager.get_non_image_titles()
    assert len(windows["text_windows"]) == 1
    assert windows["text_windows"][0].get_title() == "hello.py"


def test_none_editor_from_listener_is_tolerated(tmp_path, monkeypatch):
    py_file = tmp_path / "hello.py"
    py_file.write_text("print(1)\n", encoding="utf-8")
    monkeypatch.setattr(editor, "show_listener", lambda rows, cols, fs, opts: None)

    assert opener.open(str(py_file)) is None


def test_opening_tiff_still_opens_image_plus_unchanged(tmp_path, windows, monkeypatch):
    tif_file = tmp_path / "sample.tif"
    pixels = np.arange(64, dtype=np.uint8).reshape(8, 8)
    tifffile.imwrite(str(tif_file), pixels, imagej=True)

    shown = []

    def on_image(imp):
        shown.append(imp)
        WindowManager.set_current_image(imp)

    monkeypatch.setattr(image_plus, "show_listener", on_image)

    executer.run_with_options("Open...", f"path=[{tif_file}]")

    assert windows["editors"] == []
    assert windows["file_window_calls"] == []
    assert len(shown) == 1
    imp = WindowManager.current_image
    assert imp is shown[0]
    assert imp.title == "sample.tif"
    assert (imp.width, imp.height, imp.bit_depth()) == (8, 8, 8)
    assert np.array_equal(imp.plane(), pixels)
