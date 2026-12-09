"""Batch 35 (B35-1) tests for completed Bucket-E hyperstacks & converters."""

from __future__ import annotations

import ast
import pathlib

import numpy as np
import pytest

from pyfiji.ij1 import (
    color_processor,
    composite_converter,
    composite_image,
    contrast_adjuster,
    converter,
    generic_dialog,
    hyper_stack_reducer,
    image_converter,
    image_plus,
    image_stack,
    image_window,
    lut_applier,
    macro,
    orthogonal_views,
    rgb_stack_converter,
    rgb_stack_merge,
    roi,
    stack_processor,
    stack_reverser,
    sub_hyperstack_maker,
    substack_maker,
    undo,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1_DIR = REPO_ROOT / "src" / "pyfiji" / "ij1"

NO_NOT_TRANSCRIBED_MODULES = (
    "sub_hyperstack_maker.py",
    "substack_maker.py",
    "composite_converter.py",
    "rgb_stack_converter.py",
    "hyper_stack_reducer.py",
    "converter.py",
    "rgb_stack_merge.py",
    "stack_reverser.py",
    "orthogonal_views.py",
    "lut_applier.py",
    "stack_processor.py",
    "image_converter.py",
)

ALL_IJ1_WRITE_SET = (*NO_NOT_TRANSCRIBED_MODULES, "image_window.py")


@pytest.fixture(autouse=True)
def _reset_ij1_state():
    WindowManager.reset()
    image_window.clear_next_location()
    orthogonal_views.Orthogonal_Views.instance = None
    orthogonal_views.Orthogonal_Views.xz_id = 0
    orthogonal_views.Orthogonal_Views.yz_id = 0
    orthogonal_views.Orthogonal_Views.previous_id = 0
    orthogonal_views.Orthogonal_Views.previous_x = 0
    orthogonal_views.Orthogonal_Views.previous_y = 0
    undo.Undo.reset()
    contrast_adjuster.instance = None
    rgb_stack_merge._static_create_composite = True
    rgb_stack_merge._static_keep = False
    rgb_stack_merge._static_ignore_luts = False
    hyper_stack_reducer.STATICS["keep"] = True
    substack_maker.reset_statics()
    macro.set_options(None)
    IJ.set_macro_running(False)
    old_listener = image_plus.show_listener
    old_measurer = generic_dialog.measurer
    generic_dialog.measurer = lambda: (lambda text: len(text) * 7)
    yield
    generic_dialog.measurer = old_measurer
    image_plus.show_listener = old_listener
    WindowManager.reset()
    image_window.clear_next_location()
    orthogonal_views.Orthogonal_Views.instance = None
    undo.Undo.reset()
    contrast_adjuster.instance = None
    macro.set_options(None)
    IJ.set_macro_running(False)


# ---------------------------------------------------------------------------
# AST & static-hygiene verification across all B35-1 ij1 modules
# ---------------------------------------------------------------------------


def test_zero_not_transcribed_raises_in_bucket_e_modules():
    """All 12 Bucket-E / new modules must contain 0 Raise(NotTranscribed) nodes."""
    for rel in NO_NOT_TRANSCRIBED_MODULES:
        tree = ast.parse((IJ1_DIR / rel).read_text(encoding="utf-8"), filename=rel)
        raises = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Raise) and node.exc is not None:
                exc_src = ast.unparse(node.exc)
                if "NotTranscribed" in exc_src:
                    raises.append((node.lineno, exc_src))
        assert raises == [], f"{rel} still raises NotTranscribed: {raises}"


def test_no_forbidden_dynamic_dispatch_or_connect_in_write_set():
    """Never call getattr(obj, name)(), TABLE[key](), or .connect(...) inside ij1 write set."""
    for rel in ALL_IJ1_WRITE_SET:
        tree = ast.parse((IJ1_DIR / rel).read_text(encoding="utf-8"), filename=rel)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if (
                    isinstance(node.func, ast.Call)
                    and isinstance(node.func.func, ast.Name)
                    and node.func.func.id == "getattr"
                ):
                    raise AssertionError(f"{rel}:{node.lineno} uses getattr(...)()")
                if isinstance(node.func, ast.Subscript):
                    raise AssertionError(f"{rel}:{node.lineno} uses subscript call")
                if isinstance(node.func, ast.Attribute) and node.func.attr == "connect":
                    raise AssertionError(f"{rel}:{node.lineno} calls .connect(...)")


# ---------------------------------------------------------------------------
# Item 1: SubHyperstackMaker + SubstackMaker delegation
# ---------------------------------------------------------------------------


def test_sub_hyperstack_maker_parse_list_and_validation():
    assert sub_hyperstack_maker.parse_list("1, 3-5, 2-6-2", 6) == [1, 3, 4, 5, 2, 4, 6]
    with pytest.raises(ValueError, match="Invalid number"):
        sub_hyperstack_maker.parse_list("0", 4)
    with pytest.raises(ValueError, match="Invalid number"):
        sub_hyperstack_maker.parse_list("5", 4)
    with pytest.raises(ValueError, match="Invalid range"):
        sub_hyperstack_maker.parse_list("3-1", 4)
    with pytest.raises(ValueError, match=r"Invalid integer|Invalid range"):
        sub_hyperstack_maker.parse_list("1-3-0", 4)


def test_sub_hyperstack_maker_slices_planes_luts_ranges_and_labels():
    # 3 channels, 4 slices, 2 frames, 4x4 uint16
    arr = np.zeros((2, 4, 3, 4, 4), dtype=np.uint16)
    for t in range(2):
        for z in range(4):
            for c in range(3):
                arr[t, z, c] = (c + 1) * 1000 + (z + 1) * 100 + (t + 1)
    imp = ImagePlus("hyper", arr, GRAY16)
    imp.set_dimensions(3, 4, 2)
    for idx in range(1, imp.stack_size() + 1):
        imp.set_slice_label(f"lbl-{idx}", idx)
    imp = composite_image.wrap(imp, composite_image.COLOR)
    luts = [
        composite_image.lut_from_color((255, 0, 0)),
        composite_image.lut_from_color((0, 255, 0)),
        composite_image.lut_from_color((0, 0, 255)),
    ]
    for ch, (lut_obj, rng) in enumerate(zip(luts, ((10.0, 500.0), (20.0, 800.0), (30.0, 900.0)), strict=False), start=1):
        composite_image.set_channel_lut(imp, lut_obj, ch)
        imp.set_position(ch, 1, 1)
        imp.set_display_range(*rng)
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, unit="um")
    imp.set_calibration(cal)

    out = sub_hyperstack_maker.make_subhyperstack(imp, "3,1", "2-4-2", "2")
    assert out is not imp
    assert out.composite
    assert out.display_mode == composite_image.COLOR
    assert (out.n_channels, out.n_slices, out.n_frames) == (2, 2, 1)
    # Channel 1 of output <- channel 3 of input; z=2,4; t=2
    assert int(out.plane(1, 1, 1)[0, 0]) == 3202
    assert int(out.plane(1, 2, 1)[0, 0]) == 3402
    assert int(out.plane(2, 1, 1)[0, 0]) == 1202
    assert int(out.plane(2, 2, 1)[0, 0]) == 1402
    # Check labels & calibration & per-channel LUT + display range
    assert out.slice_label(out.stack_index(1, 1, 1)) == f"lbl-{imp.stack_index(3, 2, 2)}"
    assert out.slice_label(out.stack_index(2, 2, 1)) == f"lbl-{imp.stack_index(1, 4, 2)}"
    assert out.calibration.pixel_width == pytest.approx(0.5)
    assert np.array_equal(composite_image.get_channel_lut(out, 1).palette, luts[2].palette)
    assert np.array_equal(composite_image.get_channel_lut(out, 2).palette, luts[0].palette)
    out.set_position(1, 1, 1)
    assert out.display_range() == pytest.approx((30.0, 900.0))
    out.set_position(2, 1, 1)
    assert out.display_range() == pytest.approx((10.0, 500.0))


def test_substack_maker_delegates_hyperstack_to_sub_hyperstack_maker():
    arr = np.arange(2 * 3 * 2 * 4 * 4, dtype=np.uint8).reshape(2, 3, 2, 4, 4)
    imp = ImagePlus("hs", arr, GRAY8)
    imp.set_dimensions(2, 3, 2)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    shown = []
    image_plus.show_listener = lambda im: shown.append(im)
    WindowManager.set_current_image(imp)
    macro.set_options("channels=2 slices=1-2 frames=2")
    IJ.set_macro_running(True)

    substack_maker.SubstackMaker().run("")
    assert len(shown) == 1
    out = shown[0]
    assert (out.n_channels, out.n_slices, out.n_frames) == (1, 2, 1)
    assert np.array_equal(out.plane(1, 1, 1), imp.plane(2, 1, 2))
    assert np.array_equal(out.plane(1, 2, 1), imp.plane(2, 2, 2))


# ---------------------------------------------------------------------------
# Item 2: ImageWindow.set_next_location + CompositeConverter + RGBStackConverter
# ---------------------------------------------------------------------------


def test_image_window_next_location_one_shot_consume():
    cascade = image_window.WindowCascade()
    image_window.set_next_location(412, 287)
    assert image_window.get_next_location() == (412, 287)
    bounds1, _mag1 = image_window.place_window(
        cascade, 100, 100, 1, (10, 10, 800, 100), (0, 0, 1920, 1080), ()
    )
    assert bounds1[:2] == (412, 287)
    assert image_window.get_next_location() is None

    bounds2, _mag2 = image_window.place_window(
        cascade, 100, 100, 2, (10, 10, 800, 100), (0, 0, 1920, 1080), ()
    )
    assert bounds2[:2] != (412, 287)


def test_composite_converter_preserves_window_location_and_handles_stub():
    # Case A: 24-bit RGB image with ImageWindow
    rgb_arr = np.full((1, 1, 1, 8, 8), 0xFF112233, dtype=np.uint32)
    imp = ImagePlus("rgb", rgb_arr, COLOR_RGB)
    win = image_window.ImageWindow(imp, location=(321, 145))
    imp.win = win
    shown = []
    image_plus.show_listener = lambda im: shown.append(im)
    WindowManager.set_current_image(imp)

    composite_converter.CompositeConverter().run("")
    assert image_window.get_next_location() == (321, 145)
    assert len(shown) == 1 and shown[0].composite

    # Case B: multi-slice stack with stub window that only implements close()
    image_window.clear_next_location()

    class _StubWin:
        def __init__(self):
            self.closed = False

        def close(self):
            self.closed = True

    stk = np.zeros((1, 3, 1, 8, 8), dtype=np.uint8)
    imp2 = ImagePlus("stk3", stk, GRAY8)
    stub = _StubWin()
    imp2.win = stub
    shown2 = []
    image_plus.show_listener = lambda im: shown2.append(im)
    WindowManager.set_current_image(imp2)
    macro.set_options("display=Composite")
    IJ.set_macro_running(True)

    composite_converter.CompositeConverter().run("")
    assert stub.closed is True
    assert len(shown2) == 1 and shown2[0].composite


def test_rgb_stack_converter_preserves_window_location():
    arr = np.zeros((1, 1, 2, 8, 8), dtype=np.uint8)
    arr[0, 0, 0] = 200
    arr[0, 0, 1] = 100
    imp = ImagePlus("comp", arr, GRAY8)
    imp.set_dimensions(2, 1, 1)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    imp.win = image_window.ImageWindow(imp, location=(505, 222))
    shown = []
    image_plus.show_listener = lambda im: shown.append(im)

    rgb_stack_converter.convert_to_rgb(imp)
    assert image_window.get_next_location() == (505, 222)
    assert len(shown) == 1
    assert imp.image_type == COLOR_RGB


# ---------------------------------------------------------------------------
# Item 3: HyperStackReducer Grays & headless set_image arms
# ---------------------------------------------------------------------------


def test_hyper_stack_reducer_grayscale_and_headless_set_image():
    arr = np.zeros((1, 2, 2, 6, 6), dtype=np.uint8)
    arr[0, 0, 0] = 10
    arr[0, 1, 0] = 20
    arr[0, 0, 1] = 30
    arr[0, 1, 1] = 40
    imp = ImagePlus("hs_gray", arr, GRAY8)
    imp.set_dimensions(2, 2, 1)
    imp = composite_image.wrap(imp, composite_image.GRAYSCALE)
    assert imp.get_window() is None

    reducer = hyper_stack_reducer.HyperStackReducer()
    reducer.imp = imp
    reducer.channels1 = 2
    reducer.slices1 = 2
    reducer.frames1 = 1
    WindowManager.set_current_image(imp)
    macro.set_options("frames keep=false")  # reduce to single channel & slice, no keep
    hyper_stack_reducer.STATICS["keep"] = False
    IJ.set_macro_running(True)

    # Run grayscale reduction headless via HyperStackReducer().run("") (keep=False -> imp.set_image)
    arr2 = np.zeros((1, 1, 2, 6, 6), dtype=np.uint8)
    arr2[0, 0, 0] = 55
    arr2[0, 0, 1] = 99
    imp_hs = ImagePlus("hs2", arr2, GRAY8)
    imp_hs.set_dimensions(2, 1, 1)
    imp_hs = composite_image.wrap(imp_hs, composite_image.GRAYSCALE)
    WindowManager.set_current_image(imp_hs)
    macro.set_options(" ")
    IJ.set_macro_running(True)
    reducer2 = hyper_stack_reducer.HyperStackReducer()
    out = reducer2.run("")
    assert out is imp_hs
    assert imp_hs.n_channels == 1
    assert not imp_hs.composite
    assert int(imp_hs.plane(1, 1, 1)[0, 0]) == 55

    # Also exercise keep=True with Grays LUT application (:66-67)
    arr3 = np.zeros((1, 1, 2, 6, 6), dtype=np.uint8)
    arr3[0, 0, 0] = 77
    imp_hs2 = ImagePlus("hs3", arr3, GRAY8)
    imp_hs2.set_dimensions(2, 1, 1)
    imp_hs2 = composite_image.wrap(imp_hs2, composite_image.GRAYSCALE)
    shown = []
    image_plus.show_listener = lambda im: shown.append(im)
    WindowManager.set_current_image(imp_hs2)
    macro.set_options("keep")
    IJ.set_macro_running(True)
    out2 = hyper_stack_reducer.HyperStackReducer().run("")
    assert out2 is not None and out2 is not imp_hs2
    assert len(shown) == 1
    assert not out2.composite
    assert int(out2.plane(1, 1, 1)[0, 0]) == 77


# ---------------------------------------------------------------------------
# Item 4: Converter.convertCompositeToRGBStack
# ---------------------------------------------------------------------------


def test_converter_composite_to_rgb_stack():
    arr = np.zeros((1, 1, 3, 4, 4), dtype=np.uint8)
    arr[0, 0, 0] = 100
    arr[0, 0, 1] = 150
    arr[0, 0, 2] = 200
    imp = ImagePlus("c3", arr, GRAY8)
    imp.set_dimensions(3, 1, 1)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    WindowManager.set_current_image(imp)

    converter.Converter().run("RGB Stack")
    assert imp.image_type == COLOR_RGB
    assert imp.stack_size() == 3
    assert not imp.composite


# ---------------------------------------------------------------------------
# Item 5: RGBStackMerge colour-mode switch & 4+ channel single-plane flatten
# ---------------------------------------------------------------------------


def test_rgb_stack_merge_switches_color_composite_to_composite_and_returns():
    arr = np.zeros((1, 2, 2, 4, 4), dtype=np.uint8)
    imp = ImagePlus("col_comp", arr, GRAY8)
    imp.set_dimensions(2, 2, 1)
    imp = composite_image.wrap(imp, composite_image.COLOR)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    macro.set_options("c1=col_comp")
    IJ.set_macro_running(True)

    merger = rgb_stack_merge.RGBStackMerge()
    res = merger.merge_stacks_dialog()
    assert res is None
    assert imp.display_mode == composite_image.COMPOSITE


def test_rgb_stack_merge_flattens_four_channel_single_plane_composite():
    for idx, val in enumerate((100, 150, 200, 50), start=1):
        im = ImagePlus(f"ch{idx}", np.full((1, 1, 1, 4, 4), val, dtype=np.uint8), GRAY8)
        WindowManager.add_image(im)
    macro.set_options("c1=ch1 c2=ch2 c3=ch3 c4=ch4 keep")
    IJ.set_macro_running(True)
    merger = rgb_stack_merge.RGBStackMerge()
    out = merger.merge_stacks_dialog()
    assert out is not None
    assert out.title == "RGB"
    assert out.image_type == COLOR_RGB
    assert out.stack_size() == 1
    # Red=100, Green=150, Blue=200 + White(50) -> clamped RGB (150, 200, 250)
    pixel = int(out.plane(1, 1, 1)[0, 0])
    assert pixel == 0xFF96C8FA


# ---------------------------------------------------------------------------
# Item 6: StackReverser composite branch
# ---------------------------------------------------------------------------


def test_stack_reverser_handles_single_channel_composite():
    arr = np.zeros((1, 3, 1, 4, 4), dtype=np.uint8)
    arr[0, 0, 0] = 10
    arr[0, 1, 0] = 20
    arr[0, 2, 0] = 30
    imp = ImagePlus("rev", arr, GRAY8)
    imp.set_dimensions(1, 3, 1)
    imp = composite_image.wrap(imp, composite_image.COLOR)

    stack_reverser.StackReverser().flip_stack(imp)
    assert int(imp.plane(1, 1, 1)[0, 0]) == 30
    assert int(imp.plane(1, 2, 1)[0, 0]) == 20
    assert int(imp.plane(1, 3, 1)[0, 0]) == 10


# ---------------------------------------------------------------------------
# Item 7: Orthogonal_Views hyperstack support
# ---------------------------------------------------------------------------


class _StubCanvas:
    def __init__(self, imp):
        self.imp = imp
        self.magnification = 1.0
        self.src_rect = (0, 0, imp.width, imp.height)
        self.custom_roi = False

    def add_mouse_listener(self, l): pass
    def remove_mouse_listener(self, l): pass
    def add_mouse_motion_listener(self, l): pass
    def remove_mouse_motion_listener(self, l): pass
    def add_key_listener(self, l): pass
    def remove_key_listener(self, l): pass
    def set_custom_roi(self, flag):
        self.custom_roi = bool(flag)
    def get_custom_roi(self):
        return self.custom_roi
    def set_magnification(self, mag):
        self.magnification = mag
    def get_magnification(self):
        return self.magnification
    def repaint(self): pass
    def zoom_in(self, *a): pass
    def zoom_out(self, *a): pass
    def set_drawing_size(self, w, h): pass
    def get_drawing_size(self):
        return (self.imp.width, self.imp.height)
    def get_src_rect(self):
        return self.src_rect
    def src_rect_bounds(self):
        return self.src_rect


class _StubWin:
    def __init__(self, imp):
        self.imp = imp
        self.canvas = _StubCanvas(imp)
        self.x, self.y = 50, 50
        self.closed = False

    def get_image_plus(self):
        return self.imp
    def get_canvas(self):
        return self.canvas
    def get_location(self):
        return (self.x, self.y)
    def bounds(self):
        return (self.x, self.y, self.imp.width + 20, self.imp.height + 60)
    def set_location(self, x, y):
        self.x, self.y = x, y
    def set_bounds(self, *a): pass
    def add_window_listener(self, l): pass
    def remove_window_listener(self, l): pass
    def add_mouse_wheel_listener(self, l): pass
    def remove_mouse_wheel_listener(self, l): pass
    def add_focus_listener(self, l): pass
    def remove_focus_listener(self, l): pass
    def to_front(self): pass
    def update_image(self, imp): pass
    def pack(self): pass
    def is_closed(self):
        return self.closed
    def close(self):
        self.closed = True


def test_orthogonal_views_hyperstack_get_stack_exec_and_run():
    def _headless_show(im):
        w = _StubWin(im)
        im.win = w
        WindowManager.add_image(im)
        WindowManager.set_current_image(im)
        return w

    image_plus.show_listener = _headless_show

    arr = np.zeros((2, 3, 2, 6, 6), dtype=np.uint8)
    for t in range(2):
        for z in range(3):
            arr[t, z, 0] = (z + 1) * 30 + t * 5
            arr[t, z, 1] = (z + 1) * 40 + t * 5
    imp = ImagePlus("ortho_hs", arr, GRAY8)
    imp.set_dimensions(2, 3, 2)
    imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    imp.show()
    IJ.set_macro_running(True)

    ov = orthogonal_views.Orthogonal_Views()
    ov.run("")
    assert ov.hyperstack is True
    assert ov.rgb is True
    assert ov.image_stack is not None
    assert ov.image_stack.size() == 3
    assert ov.image_stack.image_type == COLOR_RGB

    # Moving channel while in COMPOSITE mode keeps cache
    imp.set_position(2, 1, 1)
    cached_stack = ov.image_stack
    ov.exec()
    assert ov.image_stack is cached_stack

    # Moving frame invalidates cache and rebuilds
    imp.set_position(2, 1, 2)
    ov.exec()
    assert ov.current_frame == 2
    assert ov.image_stack is not cached_stack

    # Switching display_mode to COLOR invalidates cache and extracts single-channel stack
    composite_image.set_mode(imp, composite_image.COLOR)
    ov.exec()
    assert ov.rgb is False
    assert ov.image_stack.image_type == GRAY8

    # Moving channel while not in COMPOSITE mode invalidates cache
    cached_color_stack = ov.image_stack
    imp.set_position(1, 1, 2)
    ov.exec()
    assert ov.image_stack is not cached_color_stack
    assert ov.current_channel == 1
    ov.dispose()


# ---------------------------------------------------------------------------
# Item 8: LutApplier COLOR_RGB single-plane & stack arms
# ---------------------------------------------------------------------------


def test_lut_applier_color_rgb_single_and_stack():
    # Single RGB plane with preview snapshot
    px = np.full((1, 1, 1, 4, 4), 0xFF4080C0, dtype=np.uint32)
    imp = ImagePlus("rgb1", px, COLOR_RGB)
    color_processor.snapshot(imp)
    imp.set_display_range(64, 192)
    color_processor.ca_snapshot(imp, True)
    IJ.set_macro_running(True)

    la = lut_applier.LutApplier()
    la.apply(imp, imp.processor())
    assert undo.Undo.what == undo.TRANSFORM
    assert color_processor.ca_snapshot(imp) is False
    # 64 -> 0, 192 -> 255, 128 -> ~128
    applied = int(imp.plane()[0, 0])
    assert (applied >> 16) & 0xFF == 0
    assert (applied & 0xFF) == 255

    # RGB stack (macro options=" " so IJ.show_message_with_cancel uses macro OK branch)
    macro.set_options(" ")
    stk = np.full((1, 2, 1, 4, 4), 0xFF4080C0, dtype=np.uint32)
    imp_stk = ImagePlus("rgb_stk", stk, COLOR_RGB)
    imp_stk.set_display_range(64, 192)
    la2 = lut_applier.LutApplier()
    la2.apply(imp_stk, imp_stk.processor())
    assert not la2.canceled
    assert color_processor.ca_snapshot(imp_stk) is False
    assert (int(imp_stk.plane(1, 2, 1)[0, 0]) & 0xFF) == 255


# ---------------------------------------------------------------------------
# Item 9: StackProcessor.apply_table across 8/16/RGB/32-bit
# ---------------------------------------------------------------------------


def test_stack_processor_apply_table_all_types():
    # 16-bit
    arr16 = np.array([[[[[10, 20], [30, 40]]]], [[[[50, 60], [70, 80]]]]], dtype=np.uint16)
    imp16 = ImagePlus("s16", arr16, GRAY16)
    lut16 = np.arange(65536, dtype=np.int32) * 2
    stack_processor.StackProcessor(image_stack.stack_of(imp16)).apply_table(lut16)
    assert int(imp16.plane(1, 1, 1)[0, 0]) == 20
    assert int(imp16.plane(1, 1, 2)[1, 1]) == 160
    with pytest.raises(ValueError, match=r"lut.length!=65536"):
        stack_processor.StackProcessor(image_stack.stack_of(imp16)).apply_table([0] * 256)

    # RGB
    arr_rgb = np.full((1, 2, 1, 2, 2), 0xFF010203, dtype=np.uint32)
    imp_rgb = ImagePlus("srgb", arr_rgb, COLOR_RGB)
    lut_rgb = [min(255, i * 10) for i in range(256)]
    stack_processor.StackProcessor(image_stack.stack_of(imp_rgb)).apply_table(lut_rgb)
    assert int(imp_rgb.plane(1, 2, 1)[0, 0]) == 0xFF0A141E

    # 32-bit float (no-op)
    arr32 = np.full((1, 2, 1, 2, 2), 1.5, dtype=np.float32)
    imp32 = ImagePlus("s32", arr32, GRAY32)
    stack_processor.StackProcessor(image_stack.stack_of(imp32)).apply_table([0] * 256)
    assert float(imp32.plane(1, 1, 1)[0, 0]) == pytest.approx(1.5)


# ---------------------------------------------------------------------------
# Item 10: ImageConverter._stack_extremes with ROI
# ---------------------------------------------------------------------------


def test_image_converter_stack_extremes_respects_roi():
    arr = np.full((1, 2, 1, 4, 4), 10, dtype=np.uint16)
    arr[0, 0, 0, 1:3, 1:3] = 200
    arr[0, 1, 0, 1:3, 1:3] = 300
    arr[0, 0, 0, 0, 0] = 5000  # outside ROI
    imp = ImagePlus("roi16", arr, GRAY16)
    imp.set_roi(roi.Roi(1, 1, 2, 2))

    lo, hi = image_converter._stack_extremes(imp)
    assert (lo, hi) == pytest.approx((200.0, 300.0))

    image_converter.convert_and_calibrate(imp, "8-bit")
    assert imp.image_type == GRAY8
    assert int(imp.plane(1, 1, 1)[1, 1]) == 0
    assert int(imp.plane(1, 2, 1)[1, 1]) >= 250
