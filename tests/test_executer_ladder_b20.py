"""Tests for closing `Executer` menu ladder gaps (B20-2): `lut`, `example`, `macro`, `repeat`."""
from __future__ import annotations

import os
import struct

import numpy as np
import pytest

from pyfiji import plugins
from pyfiji.ij1 import (
    editor,
    executer,
    image_plus,
    lut_loader,
    macro,
    macro_installer,
    menus,
    open_dialog,
    prefs,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor


def _make_raw_lut_bytes(seed: int = 0) -> bytes:
    """Build a deterministic 768-byte raw LUT (256 R, 256 G, 256 B)."""
    r = bytes((i + seed) & 0xFF for i in range(256))
    g = bytes((255 - i + seed) & 0xFF for i in range(256))
    b = bytes(((i * 3) + seed) & 0xFF for i in range(256))
    return r + g + b


def _make_nih_lut_bytes() -> bytes:
    """Build a valid 32-byte-header NIH Image 'ICOL' LUT file (256 colors)."""
    header = struct.pack(">IhhhhQQI", lut_loader.NIH_MAGIC, 1, 256, 0, 255, 0, 0, 0)
    return header + _make_raw_lut_bytes(seed=17)


@pytest.fixture(autouse=True)
def _clean_state(app):
    """Isolate headless listeners, WindowManager, menus, prefs, and IJ statics."""
    saved_editor_listener = editor.show_listener
    saved_image_listener = image_plus.show_listener
    saved_log_listener = IJ.log_listener
    IJ.log_listener = None
    WindowManager.reset()
    editor.reset()
    open_dialog.reset()
    macro.reset()
    prefs.reset()
    menus.reset_menu_bar()
    executer.set_as_repeat_command(None)
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.get_error_message()
    try:
        yield
    finally:
        editor.show_listener = saved_editor_listener
        image_plus.show_listener = saved_image_listener
        IJ.log_listener = saved_log_listener
        WindowManager.reset()
        editor.reset()
        open_dialog.reset()
        macro.reset()
        prefs.reset()
        menus.reset_menu_bar()
        executer.set_as_repeat_command(None)
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.get_error_message()


@pytest.fixture
def stub_editor(app):
    """Install a headless-safe `editor.show_listener` (never calls Qt `.show()`)."""
    opened: list[Editor] = []

    def listener(rows, columns, font_size, options):
        win = Editor(rows, columns, font_size, options)
        opened.append(win)
        return win

    editor.show_listener = listener
    try:
        yield opened
    finally:
        for win in opened:
            win.close()
        editor.show_listener = None


# ---------------------------------------------------------------------------
# 1. `lut` rung: Image > Lookup Tables > <name>
# ---------------------------------------------------------------------------

def test_lut_rung_loads_custom_lut_and_matches_lut_loader(tmp_path):
    luts_dir = tmp_path / "luts"
    luts_dir.mkdir()
    lut_file = luts_dir / "Cyan_Hot.lut"
    lut_file.write_bytes(_make_raw_lut_bytes(seed=9))

    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()

    pixels = np.arange(16, dtype=np.uint8).reshape(4, 4)
    imp_exec = ImagePlus.from_array("exec_img", pixels.copy(), image_type=GRAY8)
    imp_ref = ImagePlus.from_array("ref_img", pixels.copy(), image_type=GRAY8)

    open_dialog.set_last_directory(str(tmp_path) + os.sep)
    WindowManager.set_current_image(imp_exec)
    executer.Executer("Cyan Hot").run()

    WindowManager.set_current_image(imp_ref)
    lut_loader.LutLoader().run(str(lut_file))

    from pyfiji.ij1.lut import NAME_KEY

    assert np.array_equal(imp_exec.luts[0].palette, imp_ref.luts[0].palette)
    assert np.array_equal(imp_exec.color_model.palette, imp_ref.color_model.palette)
    assert open_dialog.get_last_directory() == str(tmp_path) + os.sep
    assert imp_exec.get_prop(NAME_KEY) == imp_ref.get_prop(NAME_KEY) == "Cyan_Hot"


def test_lut_rung_supports_nih_icol_and_viridis_spelling(tmp_path):
    luts_dir = tmp_path / "luts"
    luts_dir.mkdir()
    viridis_file = luts_dir / "mpl-viridis.lut"
    viridis_file.write_bytes(_make_nih_lut_bytes())

    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()

    imp = ImagePlus.from_array("v_img", np.zeros((4, 4), dtype=np.uint8), image_type=GRAY8)
    WindowManager.set_current_image(imp)
    executer.run("viridis")

    expected = lut_loader.open_lut(str(viridis_file))
    assert expected is not None
    assert np.array_equal(imp.luts[0].palette, expected.palette)


def test_lut_rung_with_no_image_does_not_open_window(tmp_path):
    luts_dir = tmp_path / "luts"
    luts_dir.mkdir()
    (luts_dir / "Custom.lut").write_bytes(_make_raw_lut_bytes(seed=3))

    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()

    shown = []
    image_plus.show_listener = shown.append
    assert WindowManager.current_image is None
    assert executer.Executer("Custom").run() is None
    assert shown == []


# ---------------------------------------------------------------------------
# 2. `example` rung: Help > Examples > ...
# ---------------------------------------------------------------------------

def test_example_rung_opens_ijm_and_py_into_stub_editor(tmp_path, stub_editor):
    examples = tmp_path / "macros" / "Examples"
    (examples / "Macro").mkdir(parents=True)
    (examples / "Python").mkdir(parents=True)
    (examples / "Macro" / "Sphere.ijm").write_text('print("from ijm example");\n', encoding="utf-8")
    (examples / "Python" / "Sphere.py").write_text('print("from py example")\n', encoding="utf-8")

    prefs.set_home_dir(str(tmp_path))
    prefs.set_auto_run_examples(False)
    menus.menu_bar()

    executer.Executer("Sphere.ijm").run()
    executer.Executer("Sphere.py").run()

    assert len(stub_editor) == 2
    ed_ijm, ed_py = stub_editor
    assert ed_ijm.get_title() == "Sphere.ijm"
    assert ed_ijm.language == "Macro"
    assert ed_ijm.install_button is True
    assert ed_ijm.get_text() == 'print("from ijm example");\n'
    assert not ed_ijm.isVisible()

    assert ed_py.get_title() == "Sphere.py"
    assert ed_py.language == "Python"
    assert ed_py.install_button is False
    assert ed_py.get_text() == 'print("from py example")\n'
    assert not ed_py.isVisible()
    assert IJ.logs == []


def test_example_rung_autoruns_ijm_and_py_when_enabled_and_skips_tools(tmp_path, stub_editor):
    examples = tmp_path / "macros" / "Examples"
    (examples / "Macro").mkdir(parents=True)
    (examples / "Tools").mkdir(parents=True)
    (examples / "Python").mkdir(parents=True)
    (examples / "Macro" / "Auto_Hello.ijm").write_text('print("auto ijm");\n', encoding="utf-8")
    (examples / "Tools" / "Circle_Tool.ijm").write_text('print("tool should not autorun");\n', encoding="utf-8")
    (examples / "Python" / "Auto_Py.py").write_text(
        'from pyfiji.ij1.ij import IJ\nIJ.log("auto py")\n', encoding="utf-8")

    prefs.set_home_dir(str(tmp_path))
    prefs.set_auto_run_examples(True)
    menus.menu_bar()

    executer.run("Auto_Hello.ijm")
    executer.run("Circle_Tool.ijm")
    executer.run("Auto_Py.py")

    assert IJ.logs == ["auto ijm", "auto py"]


@pytest.mark.parametrize("cmd,expected_fragment", [
    ("Sphere.js", "JavaScript interpreter"),
    ("Sphere.bsh", "BeanShell interpreter"),
    ("Sphere_.java", "Java compiler"),
    ("Sphere.rb", "Ruby (JRuby) interpreter"),
    ("Plasma_Cloud.clj", "Clojure interpreter"),
])
def test_example_rung_refuses_non_python_jvm_script_languages(tmp_path, stub_editor, cmd, expected_fragment):
    examples = tmp_path / "macros" / "Examples"
    (examples / "JavaScript").mkdir(parents=True)
    (examples / "JavaScript" / "Sphere.js").write_text("IJ.log('js');\n", encoding="utf-8")
    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()

    with pytest.raises(NotTranscribed) as exc_info:
        executer.Executer(cmd).run()
    assert expected_fragment in str(exc_info.value)
    assert stub_editor == []


def test_example_rung_refuses_missing_local_ijm_or_py_example(tmp_path, stub_editor):
    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()

    with pytest.raises(NotTranscribed, match=executer.LADDER_GAPS["example"]):
        executer.Executer("Missing_Example.ijm").run()
    with pytest.raises(NotTranscribed, match=executer.LADDER_GAPS["example"]):
        executer.Executer("Missing_Example.py").run()
    assert stub_editor == []


# ---------------------------------------------------------------------------
# 3. `macro` rung: installed .ijm / .txt macro files under macros/ or plugins/
# ---------------------------------------------------------------------------

def test_macro_rung_runs_installed_ijm_and_txt_files_with_side_effects(tmp_path):
    macros_dir = tmp_path / "macros"
    plugins_dir = tmp_path / "plugins"
    macros_dir.mkdir()
    plugins_dir.mkdir()
    (macros_dir / "invert_and_log.ijm").write_text(
        'run("Invert");\nprint("macro ran");\n', encoding="utf-8")
    (plugins_dir / "Plugin_Note.txt").write_text(
        'print("txt macro ran");\n', encoding="utf-8")

    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()

    pixels = np.array([[0, 10], [200, 255]], dtype=np.uint8)
    imp = ImagePlus.from_array("macro_target", pixels.copy(), image_type=GRAY8)
    WindowManager.set_current_image(imp)

    executer.Executer("invert_and_log.ijm").run()
    assert np.array_equal(imp.plane(), 255 - pixels)
    assert IJ.logs == ["macro ran"]

    executer.Executer("Plugin Note").run()
    assert IJ.logs == ["macro ran", "txt macro ran"]


def test_macro_rung_in_memory_declaration_still_refuses_and_shadows_lut(tmp_path):
    luts_dir = tmp_path / "luts"
    luts_dir.mkdir()
    (luts_dir / "Shadowed.lut").write_bytes(_make_raw_lut_bytes())
    prefs.set_home_dir(str(tmp_path))
    menus.menu_bar()
    macro_installer.install('macro "Shadowed" {}')

    with pytest.raises(NotTranscribed, match=executer.LADDER_GAPS["macro"]):
        executer.Executer("Shadowed").run()


# ---------------------------------------------------------------------------
# 4. `repeat` rung + ADR 0020 undeclared plugins/*.py refusal
# ---------------------------------------------------------------------------

def test_repeat_rung_runs_macro_source_from_repeat_slot_and_table_commands():
    executer.set_as_repeat_command('print("repeated macro");')
    ex = executer.Executer("Repeat Command")
    ex.start().join(timeout=10)
    assert ex.repeating_command is True
    assert IJ.logs == ["repeated macro"]

    # Non-repeating else_branch still does not execute raw macro source: it falls off the
    # ladder into `IJ.error("Unrecognized command: …")` (`Executer.java:179-180`).
    IJ.logs.clear()
    assert executer.else_branch('print("not repeating");', repeating=False) is None
    assert IJ.logs == ['<<error>> Unrecognized command: "print("not repeating");"']
    assert macro.aborted() is True
    macro.reset_abort()
    IJ.last_error_message = None
    IJ.logs.clear()

    # Ordinary table commands still repeat via COMMANDS.
    imp = ImagePlus.from_array("rep_img", np.array([[10, 20]], dtype=np.uint8), image_type=GRAY8)
    WindowManager.set_current_image(imp)
    executer.set_as_repeat_command("Invert")
    ex2 = executer.Executer("Repeat Command")
    ex2.start().join(timeout=10)
    assert np.array_equal(imp.plane(), np.array([[245, 235]], dtype=np.uint8))


def test_adr_0020_undeclared_plugins_py_still_refuses_cleanly(tmp_path, stub_editor):
    """Undeclared `.py` files under `plugins/` are Fiji Jython scripts and MUST refuse."""
    plugins_examples = tmp_path / "plugins" / "Examples"
    plugins_examples.mkdir(parents=True)
    marker = tmp_path / "executed.txt"
    (plugins_examples / "chess_.py").write_text(
        f'open({str(marker)!r}, "w").write("ran")\n', encoding="utf-8")

    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    assert plugins.install(menus) == 0

    # Registering a `script:` row (as Fiji's legacy bridge does) refuses as Jython.
    menus.get_commands()["chess "] = "script:Examples/chess_.py"
    executer.register_menu_rows()
    with pytest.raises(NotTranscribed, match=r"Python \(Jython\) interpreter"):
        executer.run("chess ")

    # Direct Executer dispatch on the undeclared plugins/*.py path must also refuse.
    with pytest.raises(NotTranscribed):
        executer.Executer("Examples/chess_.py").run()
    with pytest.raises(NotTranscribed):
        executer.Executer("chess_.py").run()

    assert not marker.exists()
    assert stub_editor == []
