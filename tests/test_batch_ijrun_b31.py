"""Tests for B31-3: IJ.run(imp, ...), Interpreter.run_batch_macro, batch plugins, and hyperstack arms."""
from __future__ import annotations

import ast
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    batch_converter,
    batch_measure,
    batch_processor,
    binner,
    channel_splitter,
    composite_image,
    filters3d,
    image_processor,
    lut as lut_module,
    macro,
    rotator,
    save_dialog,
    undo,
)
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parents[1]
IJ1_PKG = ROOT / "src" / "pyfiji" / "ij1"


@pytest.fixture(autouse=True)
def _clean_state():
    """Reset IJ, WindowManager, macro, Undo, and rotator statics around every test."""
    WindowManager.reset()
    macro.reset()
    undo.Undo.setup(undo.NOTHING, None)
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.progress.clear()
    IJ.last_error_message = None
    IJ.redirect_error_messages(False)
    analyzer.get_results_table().reset()
    saved_meas = analyzer.get_measurements()
    saved_prec = analyzer.get_precision()
    batch_processor.BatchProcessor.save_output = True
    saved_angle = rotator.ANGLE
    saved_fill = rotator.FILL_WITH_BACKGROUND
    try:
        yield
    finally:
        analyzer.set_measurements(saved_meas)
        analyzer.set_precision(saved_prec)
        rotator._set_angle(saved_angle)
        rotator._set_fill_with_background(saved_fill)
        WindowManager.reset()
        macro.reset()
        undo.Undo.setup(undo.NOTHING, None)
        IJ.redirect_error_messages(False)
        batch_processor.BatchProcessor.save_output = True


def _write_tiff(path: pathlib.Path, arr: np.ndarray, title: str = "img") -> None:
    imp = ImagePlus.from_array(title, arr)
    if arr.ndim == 3 and arr.shape[0] > 1:
        assert FileSaver(imp).save_as_tiff_stack(str(path))
    else:
        assert FileSaver(imp).save_as_tiff(str(path))


def _make_hyperstack(c: int, z: int, t: int, h: int = 8, w: int = 8,
                     *, mode: int | None = None) -> ImagePlus:
    arr = np.arange(c * z * t * h * w, dtype=np.uint8).reshape((t, z, c, h, w))
    imp = ImagePlus.from_array("hs", arr)
    if mode is not None:
        imp.composite = True
        imp.display_mode = mode
        imp.luts = [lut_module.grayscale() for _ in range(c)]
    return imp


# ---------------------------------------------------------------------------
# 1. IJ.run(imp, ...), IJ.redirect_error_messages, IJ.save_string
# ---------------------------------------------------------------------------

def test_ij_run_three_arg_isolates_temp_current_image_and_restores_on_error(monkeypatch, capsys):
    from pyfiji.ij1 import executer

    outer = ImagePlus.from_array("outer", np.full((4, 4), 10, dtype=np.uint8))
    target = ImagePlus.from_array("target", np.full((4, 4), 20, dtype=np.uint8))
    WindowManager.set_temp_current_image(outer)

    IJ.run(target, "8-bit", "")
    assert WindowManager.temp_current_image is outer

    # Measure runs against `target` while leaving `outer` intact.
    IJ.run(target, "Measure", "")
    assert WindowManager.temp_current_image is outer
    rt = analyzer.get_results_table()
    assert rt.counter == 1
    assert rt.get_value("Mean", 0) == pytest.approx(20.0)

    # Error/NotTranscribed still restores temp_current_image in finally.
    from pyfiji.ij1.shortfall import NotTranscribed

    class _BoomCommand:
        def run(self, _arg):
            assert WindowManager.temp_current_image is target
            raise NotTranscribed("boom")

    monkeypatch.setitem(executer.COMMANDS, "_B31 Boom Test", (_BoomCommand, ""))
    with pytest.raises(NotTranscribed, match="boom"):
        IJ.run(target, "_B31 Boom Test", "")
    assert WindowManager.temp_current_image is outer

    # Two-arg IJ.run(imp, cmd) also targets imp cleanly.
    target16 = ImagePlus.from_array("t16", np.full((4, 4), 255, dtype=np.uint16))
    IJ.run(target16, "8-bit")
    assert target16.bit_depth() == 8
    assert WindowManager.temp_current_image is outer

    # IJ.run(None, cmd, opts) leaves temp_current_image untouched and measures `outer`.
    IJ.run(None, "Measure", "")
    assert WindowManager.temp_current_image is outer
    assert rt.get_value("Mean", rt.counter - 1) == pytest.approx(10.0)
    assert "1\t16\t10\t10\t10" in capsys.readouterr().out


def test_ij_redirect_error_messages_and_cleanup():
    assert not IJ.redirecting_error_messages()
    IJ.last_error_message = "stale"
    IJ.redirect_error_messages()
    assert IJ.redirecting_error_messages()
    assert IJ.last_error_message is None

    # Redirected error with Open/Reader title logs without <<error>> and skips abort.
    IJ.error("Tiff Reader", "corrupt header")
    assert IJ.logs[-1] == "Tiff Reader: corrupt header"
    assert not IJ.redirecting_error_messages()
    assert not macro.aborted()

    IJ.redirect_error_messages(True)
    IJ.error("Open Error", "missing frame")
    assert IJ.logs[-1] == "Open Error: missing frame"
    assert not IJ.redirecting_error_messages()
    assert not macro.aborted()

    # Non-Open/Reader title logs and still aborts, resetting redirect flag.
    IJ.redirect_error_messages(True)
    IJ.error("Batch", "fatal error")
    assert IJ.logs[-1] == "Batch: fatal error"
    assert not IJ.redirecting_error_messages()
    assert macro.aborted()

    # IJ.cleanup resets redirect flag.
    IJ.redirect_error_messages(True)
    assert IJ.redirecting_error_messages()
    IJ.cleanup()
    assert not IJ.redirecting_error_messages()


def test_ij_save_string_explicit_cancel_and_os_error(tmp_path, monkeypatch):
    out_file = tmp_path / "hello.txt"
    assert IJ.save_string("alpha\nbeta", str(out_file)) is None
    assert out_file.read_text(encoding="utf-8") == "alpha\nbeta"

    # OSError (writing to a directory path) returns an error string rather than raising.
    err = IJ.save_string("data", str(tmp_path))
    assert isinstance(err, str) and len(err) > 0

    # Empty path opens SaveDialog("Save String...", "Untitled", ".txt"); cancel returns None.
    seen = {}

    def _cancel_dialog(title, default_dir, default_name):
        seen["call"] = (title, default_dir, default_name)
        return None

    monkeypatch.setattr(save_dialog, "show_listener", _cancel_dialog)
    assert IJ.save_string("unused", "") is None
    assert seen["call"][0] == "Save String..."
    assert seen["call"][2] == "Untitled.txt"


# ---------------------------------------------------------------------------
# 2. Interpreter.run_batch_macro & finish_up
# ---------------------------------------------------------------------------

def test_interpreter_run_batch_macro_captures_output_and_cleans_up():
    imp = ImagePlus.from_array("src", np.full((4, 4), 10, dtype=np.uint8))
    interp = Interpreter()
    assert interp.batch_macro is False
    assert interp.batch_macro_image is None

    out = interp.run_batch_macro('run("Invert");', imp)
    assert out is imp
    assert interp.batch_macro is True
    assert interp.batch_macro_image is imp
    assert np.all(imp.plane() == 245)
    assert not macro.is_batch_mode()
    assert WindowManager.temp_current_image is None
    assert Interpreter.imageTable is None

    # Macro that creates/shows a new image returns that new image in batch_macro_image.
    imp2 = ImagePlus.from_array("orig", np.zeros((4, 4), dtype=np.uint8))
    interp2 = Interpreter()
    created = interp2.run_batch_macro('newImage("out", "8-bit white", 6, 6, 1);', imp2)
    assert created is not None
    assert created is not imp2
    assert created.title == "out"
    assert created.width == 6 and created.height == 6
    assert not macro.is_batch_mode()
    assert WindowManager.temp_current_image is None


# ---------------------------------------------------------------------------
# 3. BatchConverter, BatchMeasure, BatchProcessor
# ---------------------------------------------------------------------------

def test_batch_converter_converts_tiff_to_png_and_8bit_tiff_and_scales(tmp_path):
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    in_dir.mkdir()
    out_dir.mkdir()
    (in_dir / "subdir").mkdir()
    (in_dir / ".hidden.tif").write_bytes(b"ignore")
    (in_dir / "skip.avi").write_bytes(b"ignore")

    _write_tiff(in_dir / "img1.tif", np.full((8, 8), 42, dtype=np.uint8), "img1")
    _write_tiff(in_dir / "img16.tif", np.full((8, 8), 65535, dtype=np.uint16), "img16")

    conv = batch_converter.BatchConverter()
    conv.format = "PNG"
    conv.scale = 0.5
    conv.convert(str(in_dir), str(out_dir))
    assert (out_dir / "img1.png").exists()
    assert (out_dir / "img16.png").exists()
    assert not (out_dir / ".hidden.png").exists()
    assert not (out_dir / "skip.png").exists()

    opened = IJ.open_image(str(out_dir / "img1.png"))
    assert opened.width == 4 and opened.height == 4

    out_8bit = tmp_path / "out8"
    out_8bit.mkdir()
    conv8 = batch_converter.BatchConverter()
    conv8.format = "8-bit TIFF"
    conv8.convert(str(in_dir), str(out_8bit))
    opened16_as_8 = IJ.open_image(str(out_8bit / "img16.tif"))
    assert opened16_as_8.bit_depth() == 8


def test_batch_measure_measures_folder_images(tmp_path, monkeypatch, capsys):
    in_dir = tmp_path / "meas"
    in_dir.mkdir()
    (in_dir / ".dot.tif").write_bytes(b"ignore")
    _write_tiff(in_dir / "a.tif", np.full((4, 4), 10, dtype=np.uint8), "a")
    _write_tiff(in_dir / "b.tif", np.full((4, 4), 30, dtype=np.uint8), "b")

    monkeypatch.setattr(batch_measure, "get_directory", lambda _title: str(in_dir) + os.sep)
    batch_measure.BatchMeasure().run("")

    captured = capsys.readouterr().out
    assert "a.tif\t16\t10\t10\t10" in captured
    assert "b.tif\t16\t30\t30\t30" in captured
    assert (analyzer.get_measurements() & batch_measure.LABELS_OPTION) == batch_measure.LABELS_OPTION
    assert WindowManager.temp_current_image is None


def test_batch_processor_folder_virtual_stack_and_run_test(tmp_path, monkeypatch):
    in_dir = tmp_path / "bp_in"
    out_dir = tmp_path / "bp_out"
    in_dir.mkdir()
    out_dir.mkdir()
    _write_tiff(in_dir / "b_img.tif", np.full((4, 4), 50, dtype=np.uint8), "b_img")
    _write_tiff(in_dir / "a_img.tif", np.full((4, 4), 10, dtype=np.uint8), "a_img")

    bp = batch_processor.BatchProcessor()
    assert bp.pad(42) == "00042"
    bp.macro = 'run("Invert");'
    bp.format = "TIFF"
    bp.process(str(in_dir), str(out_dir))

    out_a = IJ.open_image(str(out_dir / "a_img.tif"))
    out_b = IJ.open_image(str(out_dir / "b_img.tif"))
    assert int(out_a.plane()[0, 0]) == 245
    assert int(out_b.plane()[0, 0]) == 205

    # Virtual stack mode saves padded slices, then invokes Image Sequence... ("use" virtual stack).
    vs_out = tmp_path / "vs_out"
    vs_out.mkdir()
    stack_arr = np.stack([np.full((4, 4), 5, dtype=np.uint8),
                          np.full((4, 4), 25, dtype=np.uint8)])
    bp_vs = batch_processor.BatchProcessor()
    bp_vs.virtual_stack = ImagePlus.from_array("vstack", stack_arr)
    bp_vs.macro = 'run("Invert");'
    bp_vs.format = "TIFF"
    # Batch 33 (`B33-4`) built directory-backed VirtualStack in FolderOpener (`use`), so this runs cleanly.
    bp_vs.process("", str(vs_out))
    assert (vs_out / "00001.tif").exists()
    assert (vs_out / "00002.tif").exists()
    assert int(IJ.open_image(str(vs_out / "00001.tif")).plane()[0, 0]) == 250
    assert int(IJ.open_image(str(vs_out / "00002.tif")).plane()[0, 0]) == 230

    # run_test with mock gd executes macro on first folder image and shows result.
    class _FakeTextArea:
        def __init__(self, text):
            self.text = text

    class _FakeField:
        def __init__(self, text):
            self.text = text

    class _FakeGD:
        def __init__(self, text):
            self._ta = _FakeTextArea(text)

        def get_text_area1(self):
            return self._ta

    class _FakeWin:
        def __init__(self, imp):
            self.imp = imp
            WindowManager.set_current_image(imp)

        def close(self):
            WindowManager.remove_image(self.imp)

    from pyfiji.ij1 import image_plus as ip_mod
    monkeypatch.setattr(ip_mod, "show_listener", lambda imp: _FakeWin(imp))

    bp_test = batch_processor.BatchProcessor()
    bp_test.input_field = _FakeField(str(in_dir))
    bp_test.gd = _FakeGD('run("Invert");')
    bp_test.run_test()
    assert bp_test.test_image != 0
    shown_imp = WindowManager.get_image(bp_test.test_image)
    assert shown_imp is not None
    # BatchProcessor.java:464-465 takes raw File.list()[0], which is filesystem-ordered on POSIX.
    first_name = batch_processor.file_list(str(in_dir))[0]
    expected_px = 245 if first_name == "a_img.tif" else 205
    assert int(shown_imp.plane()[0, 0]) == expected_px


# ---------------------------------------------------------------------------
# 4. ChannelSplitter, Binner, Filters3D, Rotator hyperstack & multi-row arms
# ---------------------------------------------------------------------------

def test_channel_splitter_grayscale_composite_hyperstack():
    imp = _make_hyperstack(2, 3, 1, 6, 6, mode=composite_image.GRAYSCALE)
    red_lut = lut_module.Lut(np.column_stack([np.arange(256, dtype=np.uint8),
                                              np.zeros(256, dtype=np.uint8),
                                              np.zeros(256, dtype=np.uint8)]))
    green_lut = lut_module.Lut(np.column_stack([np.zeros(256, dtype=np.uint8),
                                                np.arange(256, dtype=np.uint8),
                                                np.zeros(256, dtype=np.uint8)]))
    imp.luts = [red_lut, green_lut]
    split_imgs = channel_splitter.split(imp)
    assert len(split_imgs) == 2
    for c_idx, ch in enumerate(split_imgs, start=1):
        assert ch.title == f"C{c_idx}-hs"
        assert ch.n_channels == 1
        assert ch.n_slices == 3
        assert ch.color_model is not None
        # Grays LUT installed by IJ.run(imp2, "Grays", "")
        assert np.array_equal(ch.color_model.palette, lut_module.grayscale().palette)


def test_binner_multichannel_hyperstack_z_bin_and_inverting_lut():
    # Multi-channel z-bin (slices > 1, frames == 1)
    hs_z = _make_hyperstack(2, 4, 1, 8, 8)
    binned_z = binner.Binner().shrink(hs_z, 2, 2, 2, binner.AVERAGE)
    assert binned_z is hs_z
    assert (binned_z.n_channels, binned_z.n_slices, binned_z.n_frames) == (2, 2, 1)
    assert (binned_z.width, binned_z.height) == (4, 4)

    # Multi-channel t-bin (slices == 1, frames > 1)
    hs_t = _make_hyperstack(2, 1, 4, 8, 8)
    binned_t = binner.Binner().shrink(hs_t, 2, 2, 2, binner.AVERAGE)
    assert (binned_t.n_channels, binned_t.n_slices, binned_t.n_frames) == (2, 1, 2)

    # Inverting-LUT slice handling: inverted MIN on [0, 0, 255, 255]
    # invert -> [255, 255, 0, 0], MIN -> 0, invert -> 255.
    arr = np.array([[[0, 0], [255, 255]]], dtype=np.uint8)
    inv_imp = ImagePlus.from_array("inv", arr)
    image_processor.set_color_model(inv_imp, lut_module.inverting())
    out_inv = binner.Binner().shrink(inv_imp, 2, 2, 1, binner.MIN)
    assert out_inv.plane().tolist() == [[255]]


def test_filters3d_multichannel_hyperstack():
    imp = _make_hyperstack(2, 3, 1, 6, 6)
    imp.set_position(2, 2, 1)
    filters3d.filter_hyperstack(imp, filters3d.MEAN, 1, 1, 1)
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (2, 3, 1)
    assert imp.position[0] == 1


def test_rotator_enlarge_canvas():
    imp = ImagePlus.from_array("rot", np.zeros((20, 30), dtype=np.uint8))
    r = rotator.Rotator()
    r.setup("", imp)
    rotator._set_angle(45.0)
    r.enlarge_canvas()
    assert imp.width > 30
    assert imp.height > 20
    assert imp.roi is None
    assert undo.Undo.what == undo.COMPOUND_FILTER


# ---------------------------------------------------------------------------
# 5. Zero NotTranscribed raises & PySide6 isolation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("filename", [
    "batch_converter.py",
    "batch_measure.py",
    "channel_splitter.py",
    "binner.py",
    "filters3d.py",
    "rotator.py",
])
def test_zero_not_transcribed_raises(filename):
    tree = ast.parse((IJ1_PKG / filename).read_text(encoding="utf-8"), filename=filename)
    raises = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            src = ast.unparse(node.exc)
            if "NotTranscribed" in src:
                raises.append((node.lineno, src))
    assert raises == [], f"{filename} still raises NotTranscribed: {raises}"


def test_pyside6_not_imported_in_clean_subprocess(tmp_path):
    tif_path = tmp_path / "s.tif"
    _write_tiff(tif_path, np.full((8, 8), 12, dtype=np.uint8), "s")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    script = (
        "import sys, numpy as np\n"
        "from pyfiji.ij1 import (\n"
        "    batch_converter, batch_measure, batch_processor, binner,\n"
        "    channel_splitter, filters3d, image_processor, lut, rotator,\n"
        ")\n"
        "from pyfiji.ij1.ij import IJ\n"
        "from pyfiji.ij1.image_plus import ImagePlus\n"
        "from pyfiji.ij1.interpreter import Interpreter\n"
        f"conv = batch_converter.BatchConverter()\n"
        f"conv.format = 'PNG'\n"
        f"conv.convert({str(tmp_path)!r}, {str(out_dir)!r})\n"
        "imp = ImagePlus.from_array('hs', np.zeros((1, 4, 2, 6, 6), np.uint8))\n"
        "binner.Binner().shrink(imp, 2, 2, 2, binner.AVERAGE)\n"
        "filters3d.filter_hyperstack(imp, filters3d.MEAN, 1, 1, 1)\n"
        "Interpreter().run_batch_macro('run(\"Invert\");', ImagePlus.from_array('m', np.zeros((4, 4), np.uint8)))\n"
        "r = rotator.Rotator()\n"
        "rot_imp = ImagePlus.from_array('r', np.zeros((10, 12), np.uint8))\n"
        "r.setup('', rot_imp)\n"
        "r.enlarge_canvas()\n"
        "assert 'PySide6' not in sys.modules, [k for k in sys.modules if 'PySide6' in k]\n"
    )
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
    proc = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout
