"""Acceptance tests for B33-4: StackLabeler, SurfacePlotter, Functions.set_font,
Options.weights, Clipboard, and directory VirtualStack in FolderOpener.
"""
from __future__ import annotations

import ast
import io
import pathlib
import zipfile

import numpy as np
import pytest

from pyfiji.ij1 import (
    clipboard,
    color_processor,
    executer,
    folder_opener as fo,
    generic_dialog as gd,
    image_plus,
    macro,
    options,
    prefs,
    roi as roi_module,
    roi_decoder,
    roi_encoder,
    roi_manager,
    stack_labeler,
    surface_plotter,
    text_roi,
    type_converter,
    virtual_stack,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ImagePlus
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.plugin_filter_runner import PlugInFilterRunner
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _simple_measure(text, font=None):
    return len(text) * 7


@pytest.fixture(autouse=True)
def _clean_state():
    saved_weights = color_processor.weighting_factors()
    saved_show = image_plus.show_listener
    saved_gd_show = gd.show_listener
    saved_measurer = gd.measurer
    saved_macro_running = IJ.macro_running()
    saved_logs = len(IJ.logs)

    WindowManager.reset()
    image_plus.reset_clipboard()
    text_roi.reset_statics()
    stack_labeler.reset()
    surface_plotter.reset_statics()
    macro.set_options(None)
    IJ.set_macro_running(False)
    gd.measurer = lambda: _simple_measure
    if roi_manager.get_instance() is not None:
        roi_manager.get_instance().reset()

    yield

    color_processor.set_weighting_factors(*saved_weights)
    image_plus.show_listener = saved_show
    gd.show_listener = saved_gd_show
    gd.measurer = saved_measurer
    image_plus.reset_clipboard()
    text_roi.reset_statics()
    stack_labeler.reset()
    surface_plotter.reset_statics()
    macro.set_options(None)
    IJ.set_macro_running(saved_macro_running)
    WindowManager.set_temp_current_image(None)
    WindowManager.reset()
    if roi_manager.get_instance() is not None:
        roi_manager.get_instance().reset()
    del IJ.logs[saved_logs:]


# ---------------------------------------------------------------------------
# 1. StackLabeler font + overlay + Functions.set_font("user")
# ---------------------------------------------------------------------------


def test_stack_labeler_use_text_tool_font_and_overlay_and_flatten():
    text_roi.set_font("SansSerif", 15, text_roi.BOLD)
    arr = np.zeros((3, 64, 96), dtype=np.uint8)
    imp = ImagePlus.from_array("stack", arr)
    WindowManager.set_temp_current_image(imp)

    def on_show(dialog):
        # Tick " Use overlay" and " Use_text tool font"; set font size to 15
        dialog.checkbox[0].state = True
        dialog.checkbox[1].state = True
        dialog.number_field[2].text = "15"
        dialog.was_canceled = False

    gd.show_listener = on_show
    plugin = stack_labeler.StackLabeler()
    PlugInFilterRunner(plugin, "Label...", "")

    assert plugin.font == ("SansSerif", text_roi.BOLD, 15)
    assert imp.overlay is not None
    assert isinstance(imp.overlay, Overlay)
    assert len(imp.overlay) == 3
    for idx, entry in enumerate(imp.overlay, start=1):
        assert entry.subtype == roi_decoder.SUBTYPE_TEXT
        assert entry.text_font == ("SansSerif", "BOLD", 15)
        assert entry.is_non_scalable() is True
        assert entry.position == idx
        assert entry.stroke_color == (255, 255, 255)

    # Verify overlay TextRoi draws cleanly through ImagePlus.flatten()
    imp.set_slice(2)
    flat = imp.flatten()
    assert flat.image_type == COLOR_RGB
    # Slice 2's label is "1 " in white on black background, so flattened pixels differ from 0
    assert (flat.plane() != 0xFF000000).any()


def test_functions_set_font_user_reads_text_roi_defaults():
    from pyfiji.ij1.interpreter import Interpreter

    text_roi.set_font("SansSerif", 15, text_roi.BOLD, antialiased=False)
    imp = ImagePlus.from_array("img", np.zeros((32, 32), dtype=np.uint8))
    WindowManager.set_temp_current_image(imp)
    IJ.run_macro(
        'setFont("user");\n'
        'Overlay.drawString("hi", 2, 20);\n'
        'Overlay.show();\n'
    )
    assert imp.overlay is not None
    assert len(imp.overlay) == 1
    entry = imp.overlay[0]
    assert entry.text_font == ("SansSerif", "BOLD", 15)
    assert entry.anti_alias is False

    # Also verify non-measured style bits (BOLD | ITALIC) are read faithfully into Functions.font
    text_roi.set_font("Serif", 22, text_roi.BOLD | text_roi.ITALIC, antialiased=False)
    interp = Interpreter()
    interp.run('setFont("user");')
    assert interp.func.font == ("Serif", text_roi.BOLD | text_roi.ITALIC, 22)
    assert interp.func.antialiasedText is False


# ---------------------------------------------------------------------------
# 2. SurfacePlotter on a multi-slice stack
# ---------------------------------------------------------------------------


def test_surface_plotter_multi_slice_stack():
    arr = np.zeros((3, 32, 32), dtype=np.uint8)
    for z in range(3):
        arr[z, 8:24, 8:24] = (z + 1) * 60
    imp = ImagePlus.from_array("src", arr)
    WindowManager.set_temp_current_image(imp)

    shown = []
    image_plus.show_listener = lambda img: shown.append(img) or object()
    # Macro options with "stack " triggers DOES_STACKS in IJ.setup_dialog, with checkboxes false
    macro.set_options("polygon=100 stack ")
    out = surface_plotter.SurfacePlotter().run("")

    assert out is not None
    assert out.title == "Surface Plot"
    assert out.stack_size() == 3
    assert len(shown) == 1 and shown[0] is out
    # Each slice matches make_surface_plot for that source slice
    for i in range(1, 4):
        src_plane = imp.processor(1, i, 1)
        want = surface_plotter.make_surface_plot(
            src_plane,
            roi=(0, 0, 32, 32),
            calibration=imp.calibration,
            bit_depth=imp.bit_depth(),
            stack_size=3,
            source_range=src_plane.range(),
            inverted_lut=False,
            source_lut=imp.color_model,
        )
        np.testing.assert_array_equal(out.planes.plane(0, i - 1, 0), want.pixels)


# ---------------------------------------------------------------------------
# 3. TypeConverter.convert_rgb_to_byte with default and BT.601 weights
# ---------------------------------------------------------------------------


def test_type_converter_rgb_to_byte_uses_weighting_factors():
    # Pure red, green, blue, and mixed pixels
    packed = np.array(
        [[0xFFFF0000, 0xFF00FF00, 0xFF0000FF, 0xFF6496C8]],
        dtype=np.uint32,
    )

    # Default: unweighted (1/3, 1/3, 1/3)
    color_processor.set_weighting_factors(*color_processor.DEFAULT_WEIGHTS)
    out_default = type_converter.convert_rgb_to_byte(packed)
    assert out_default.tolist() == [[85, 85, 85, 150]]

    # Enable "Weighted RGB conversions" via Options.conversions (BT.601: 0.299, 0.587, 0.114)
    macro.set_options("weighted ")
    try:
        options.Options().run("conv")
    finally:
        macro.set_options(None)
    assert color_processor.weighting_factors() == (0.299, 0.587, 0.114)

    out_weighted = type_converter.convert_rgb_to_byte(packed)
    # Red: 255*0.299 + 0.5 = 76.745 -> 76
    # Green: 255*0.587 + 0.5 = 150.185 -> 150
    # Blue: 255*0.114 + 0.5 = 29.57 -> 29
    # Mixed (100,150,200): 29.9 + 88.05 + 22.8 + 0.5 = 141.25 -> 141
    assert out_weighted.tolist() == [[76, 150, 29, 141]]

    # And convert_rgb_to_float also honors the weights (without +0.5 / truncation)
    out_float = type_converter.convert_rgb_to_float(packed)
    np.testing.assert_allclose(
        out_float[0],
        [np.float32(255 * 0.299), np.float32(255 * 0.587),
         np.float32(255 * 0.114), np.float32(100 * 0.299 + 150 * 0.587 + 200 * 0.114)],
    )


# ---------------------------------------------------------------------------
# 4. Clipboard.show_internal_clipboard with non-rectangular OvalRoi
# ---------------------------------------------------------------------------


def test_show_internal_clipboard_non_rectangular_oval_clears_outside():
    arr = np.full((32, 32), 200, dtype=np.uint8)
    imp = ImagePlus.from_array("src", arr)
    imp.roi = Roi(8, 8, 16, 16, type=roi_module.OVAL)
    imp.copy(False)

    shown = []
    image_plus.show_listener = lambda img: shown.append(img) or object()
    clipboard.show_internal_clipboard()

    assert len(shown) == 1
    out = shown[0]
    assert out.title == "Clipboard"
    assert out.roi is None
    px = out.plane()
    assert px.shape == (16, 16)
    # Corner (0, 0) is outside the 16x16 oval -> cleared to background (0)
    assert px[0, 0] == 0
    # Center (8, 8) is inside the oval -> retains copied 200
    assert px[8, 8] == 200


# ---------------------------------------------------------------------------
# 5. FolderOpener virtual stack, scale < 100.0, and RoiSet.zip
# ---------------------------------------------------------------------------


def _write_pgm(path: pathlib.Path, arr: np.ndarray) -> None:
    h, w = arr.shape
    header = f"P5\n{w} {h}\n255\n".encode("ascii")
    path.write_bytes(header + arr.astype(np.uint8).tobytes())


def test_folder_opener_virtual_stack_lazy_and_accessors(tmp_path, monkeypatch):
    for idx in range(1, 4):
        _write_pgm(tmp_path / f"img_{idx:02d}.pgm",
                   np.full((8, 10), idx * 10, dtype=np.uint8))

    opened_names = []
    real_open = fo.opener.open_temp_image

    def spy_open(directory, name, silent_mode=True):
        opened_names.append(name)
        return real_open(directory, name, silent_mode=silent_mode)

    monkeypatch.setattr(fo.opener, "open_temp_image", spy_open)
    shown = []
    image_plus.show_listener = lambda img: shown.append(img) or object()
    macro.set_options(f"dir={tmp_path.as_posix()}/ sort use")
    imp = fo.FolderOpener().run("")

    assert imp is not None
    assert imp.planes.is_virtual() is True
    assert imp.is_virtual() is True
    assert isinstance(imp.planes, virtual_stack.VirtualStack)
    assert imp.stack_size() == 3
    assert (imp.width, imp.height) == (10, 8)
    # Slices 2 and 3 were NOT eagerly opened during FolderOpener.run()
    assert opened_names.count("img_02.pgm") == 0
    assert opened_names.count("img_03.pgm") == 0

    assert imp.planes.get_file_name(1) == "img_01.pgm"
    assert imp.planes.get_file_name(2) == "img_02.pgm"
    assert imp.planes.get_file_name(3) == "img_03.pgm"
    assert imp.planes.get_slice_label(2) == "img_02.pgm"

    # Lazy retrieval loads slice 3 on demand
    ip3 = imp.planes.get_processor(3)
    assert opened_names.count("img_03.pgm") == 1
    assert ip3.pixels.shape == (8, 10)
    assert int(ip3.pixels[0, 0]) == 30

    # Bit-depth coercion on VirtualStack.get_processor
    imp.planes.set_bit_depth(16)
    ip2_16 = imp.planes.get_processor(2)
    assert ip2_16.image_type == GRAY16
    assert int(ip2_16.pixels[0, 0]) == 20


def test_folder_opener_scale_below_100_and_roiset_zip(tmp_path):
    for idx in range(1, 3):
        _write_pgm(tmp_path / f"s{idx}.pgm",
                   np.full((8, 12), idx * 50, dtype=np.uint8))

    # Write a RoiSet.zip alongside the images
    roi_obj = Roi(1, 2, 4, 4, type=roi_module.RECTANGLE)
    roi_bytes = roi_encoder.save_as_byte_array(roi_obj)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("0001-0002-0001.roi", roi_bytes)
    (tmp_path / "RoiSet.zip").write_bytes(buf.getvalue())

    shown = []
    image_plus.show_listener = lambda img: shown.append(img) or object()
    macro.set_options(f"dir={tmp_path.as_posix()}/ sort scale=50")
    imp = fo.FolderOpener().run("")

    assert imp is not None
    assert imp.stack_size() == 2
    assert (imp.width, imp.height) == (6, 4)
    assert int(imp.planes.plane(0, 0, 0)[0, 0]) == 50
    assert int(imp.planes.plane(0, 1, 0)[0, 0]) == 100
    rm = roi_manager.get_instance()
    assert rm is not None and rm.get_count() == 1


# ---------------------------------------------------------------------------
# 6. AST / module invariants & LF line endings
# ---------------------------------------------------------------------------


def _not_transcribed_raise_funcs(rel_path: str) -> list[str]:
    src = (ROOT / rel_path).read_text(encoding="utf-8")
    tree = ast.parse(src)
    hits = []

    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.func = "<module>"

        def visit_FunctionDef(self, node):
            prev = self.func
            self.func = node.name
            self.generic_visit(node)
            self.func = prev

        def visit_Raise(self, node):
            exc = node.exc
            name = None
            if isinstance(exc, ast.Call):
                func = exc.func
                if isinstance(func, ast.Name):
                    name = func.id
                elif isinstance(func, ast.Attribute):
                    name = func.attr
            elif isinstance(exc, ast.Name):
                name = exc.id
            if name == "NotTranscribed":
                hits.append(self.func)
            self.generic_visit(node)

    Visitor().visit(tree)
    return hits


def test_retired_refusals_and_lf_endings():
    assert stack_labeler.NOT_TRANSCRIBED == {}
    assert surface_plotter.NOT_TRANSCRIBED == {}
    assert options.NOT_TRANSCRIBED == {}

    assert _not_transcribed_raise_funcs("src/pyfiji/ij1/stack_labeler.py") == []
    # Only the missing-font-table guard in `_fm_width` remains in surface_plotter.py
    assert _not_transcribed_raise_funcs("src/pyfiji/ij1/surface_plotter.py") == ["_fm_width"]

    for rel in (
        "src/pyfiji/ij1/text_roi.py",
        "src/pyfiji/ij1/stack_labeler.py",
        "src/pyfiji/ij1/functions.py",
        "src/pyfiji/ij1/surface_plotter.py",
        "src/pyfiji/ij1/type_converter.py",
        "src/pyfiji/ij1/options.py",
        "src/pyfiji/ij1/clipboard.py",
        "src/pyfiji/ij1/virtual_stack.py",
        "src/pyfiji/ij1/folder_opener.py",
        "tests/test_labeler_surface_clipboard_vstack_b33.py",
    ):
        assert b"\r\n" not in (ROOT / rel).read_bytes(), f"{rel} contains CRLF"
