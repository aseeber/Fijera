"""Tests for `pyfiji.ext.display` and Pythonic core ergonomics on `pyfiji.ij1`."""
from __future__ import annotations

import ast
import base64
import pathlib
import struct
import subprocess
import sys
import types
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from pyfiji.ext import display
from pyfiji.ext.virtual_stack import open_virtual_tiff
from pyfiji.ij1 import executer, menus, prefs, roi as roi_module
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.color_processor import pack_rgb
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32, ImagePlus, PlaneSource
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.plot import Plot
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import LINE, OVAL, POINT, POLYGON, POLYLINE, RECTANGLE, Roi
from pyfiji.ij1.roi_manager import RoiManager
from pyfiji.ij1.shape_roi import Path as ShapePath
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent
DISPLAY_PATH = ROOT / "src" / "pyfiji" / "ext" / "display.py"


@pytest.fixture(autouse=True)
def _clean_state(tmp_path):
    saved_commands = dict(executer.COMMANDS)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    try:
        yield
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        WindowManager.reset()


def test_display_module_has_zero_qt_imports_and_clean_provenance():
    """`display.py` opens with `NOT A TRANSCRIPTION — ` and never imports Qt."""
    source = DISPLAY_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(DISPLAY_PATH))
    doc = ast.get_docstring(tree) or ""
    assert doc.startswith("NOT A TRANSCRIPTION — ")

    forbidden_prefixes = ("PySide6", "shiboken6", "pyfiji.ui")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(forbidden_prefixes)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert not mod.startswith(forbidden_prefixes)

    code = (
        "import sys\n"
        "from pyfiji.ext import display\n"
        "display.install()\n"
        "bad = [m for m in sys.modules if m.startswith(('PySide6', 'shiboken6', 'pyfiji.ui'))]\n"
        "assert not bad, f'Unexpected Qt imports: {bad}'\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_install_is_idempotent_and_adds_zero_invented_rows():
    """`display.install(menus)` attaches `_repr_*_` hooks with zero menu/command additions."""
    before_cmds = dict(menus.get_commands())
    before_exec = dict(executer.COMMANDS)

    assert display.install(menus) == []
    assert display.install(menus) == []
    assert menus.get_commands() == before_cmds
    assert executer.COMMANDS == before_exec

    for cls, attrs in (
        (ImagePlus, ("_repr_html_", "_repr_png_")),
        (ResultsTable, ("_repr_html_",)),
        (Roi, ("_repr_svg_",)),
        (Overlay, ("_repr_svg_",)),
        (RoiManager, ("_repr_svg_",)),
        (Plot, ("_repr_svg_",)),
    ):
        for attr in attrs:
            assert callable(getattr(cls, attr, None))

    import ij

    assert display.install() == []
    assert callable(getattr(ij.ImagePlus, "_repr_html_", None))
    assert callable(getattr(ij.ImagePlus, "_repr_png_", None))


def test_virtual_stack_renders_only_active_slice(tmp_path):
    """Rendering a `VirtualImagePlus` or spy `PlaneSource` reads ONLY the active `(z, t)` slice."""
    class _SpyVirtualPlanes(PlaneSource):
        def __init__(self, data: np.ndarray) -> None:
            self._data = data
            self.reads: list[tuple[int, int, int]] = []

        @property
        def shape(self):
            return self._data.shape

        @property
        def dtype(self):
            return self._data.dtype

        def plane(self, t: int, z: int, c: int) -> np.ndarray:
            self.reads.append((t, z, c))
            return self._data[t, z, c]

        def reshaped(self, nT: int, nZ: int, nC: int) -> PlaneSource:
            return self

        def is_virtual(self) -> bool:
            return True

    data = np.arange(3 * 4 * 1 * 16 * 20, dtype=np.uint16).reshape(3, 4, 1, 16, 20)
    spy = _SpyVirtualPlanes(data)
    imp = ImagePlus("spy_virtual.tif", spy, image_type=GRAY16)
    imp.set_display_range(0, 5000)
    imp.set_position(1, 3, 2)  # 1-based -> t=1, z=2

    display.install()
    png = imp._repr_png_()
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert spy.reads == [(1, 2, 0)]

    spy.reads.clear()
    html_out = imp._repr_html_()
    assert "spy_virtual.tif" in html_out
    assert "virtual" in html_out
    assert "z=3/4, t=2/3" in html_out
    # render_image_html calls render_image_png + _active_slice_pixels, both ONLY on (1, 2, 0)
    assert set(spy.reads) == {(1, 2, 0)}

    # Explicit slice_z / frame_t never touches imp.current_slice
    spy.reads.clear()
    html_other = display.render_image_html(imp, slice_z=0, frame_t=0)
    assert "z=1/4, t=1/3" in html_other
    assert set(spy.reads) == {(0, 0, 0)}

    # Also test real TiffVirtualStack via open_virtual_tiff
    tifffile = pytest.importorskip("tifffile")
    tiff_path = tmp_path / "stack.tif"
    vol = np.stack([np.full((16, 16), i * 30, dtype=np.uint8) for i in range(6)], axis=0)
    tifffile.imwrite(str(tiff_path), vol)

    with open_virtual_tiff(tiff_path, cache_size=2) as v_imp:
        v_imp.set_slice(4)
        # Clear slice-1 cache warm from open_virtual_tiff
        v_imp.planes.clear_cache()
        misses_before = v_imp.planes.cache_misses
        html_v = display.render_image_html(v_imp)
        assert v_imp.planes.cache_misses - misses_before == 1
        assert v_imp.planes.cached_slices() == (4,)
        assert "stack.tif" in html_v


def test_render_image_png_and_html_formats_and_resizing():
    """`render_image_png` and `render_image_html` handle RGB, float, calibration, and resizing."""
    # Large image resized to max_width=64
    arr = np.linspace(0, 1000, 128 * 256, dtype=np.float32).reshape(128, 256)
    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.25
    cal.unit = "um"
    imp = ImagePlus.from_array("wide<test>.tif", arr, image_type=GRAY32, calibration=cal)
    imp.set_display_range(0.0, 1000.0)

    png = display.render_image_png(imp, max_width=64)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    ihdr_len, ihdr_tag = struct.unpack(">I4s", png[8:16])
    assert ihdr_tag == b"IHDR" and ihdr_len == 13
    w, h = struct.unpack(">II", png[16:24])
    assert (w, h) == (64, 32)

    card = display.render_image_html(imp, max_width=64)
    assert "wide&lt;test&gt;.tif" in card
    assert "256 &times; 128" in card
    assert "32-bit float32" in card
    assert "0.25&times;0.25 um/px" in card
    assert "data:image/png;base64," in card
    assert "<svg " in card

    # Decode embedded PNG to verify validity
    b64_part = card.split("data:image/png;base64,", 1)[1].split('"', 1)[0]
    assert base64.b64decode(b64_part).startswith(b"\x89PNG\r\n\x1a\n")

    # COLOR_RGB image
    rgb_arr = np.zeros((16, 24, 3), dtype=np.uint8)
    rgb_arr[..., 0] = 200
    rgb_arr[..., 2] = 50
    rgb_imp = ImagePlus.from_array("rgb.tif", pack_rgb(rgb_arr), image_type=COLOR_RGB)
    rgb_html = display.render_image_html(rgb_imp)
    assert "24-bit RGB" in rgb_html
    assert "24 &times; 16" in rgb_html

    # Multi-channel composite with custom LUT
    ch_arr = np.zeros((1, 1, 2, 12, 12), dtype=np.uint8)
    ch_arr[0, 0, 0] = 180
    ch_arr[0, 0, 1] = 120
    lut_r = Lut(np.stack([np.arange(256, dtype=np.uint8), np.zeros(256, dtype=np.uint8), np.zeros(256, dtype=np.uint8)], axis=1))
    lut_g = Lut(np.stack([np.zeros(256, dtype=np.uint8), np.arange(256, dtype=np.uint8), np.zeros(256, dtype=np.uint8)], axis=1))
    comp_imp = ImagePlus("comp.tif", ch_arr, luts=[lut_r, lut_g], composite=True)
    comp_html = display.render_image_html(comp_imp)
    assert "C=2 Z=1 T=1" in comp_html


def test_results_table_repr_and_html():
    """`ResultsTable.__repr__` and `render_results_html` format rows, labels, and truncation."""
    display.install()
    empty_rt = ResultsTable()
    assert "ResultsTable" in repr(empty_rt)
    assert "rows=0" in repr(empty_rt)
    empty_html = empty_rt._repr_html_()
    assert "No rows" in empty_html

    rt = ResultsTable()
    rt.title = "Spots<1>"
    rt.show_row_numbers(True)
    for i in range(12):
        rt.increment_counter()
        rt.add_label(f"cell_{i}")
        rt.add_value("Area", 10 + i)
        rt.add_value("Mean", 2.5 * i)

    r_str = repr(rt)
    assert "Spots<1>" in r_str
    assert "rows=12" in r_str
    assert "cols=3" in r_str

    html_out = display.render_results_html(rt, max_rows=5)
    assert "Spots&lt;1&gt;" in html_out
    assert "cell_0" in html_out
    assert "cell_4" in html_out
    assert "cell_5" not in html_out
    assert "showing first 5 of 12" in html_out


def test_roi_overlay_roimanager_plot_repr_and_svg():
    """`Roi`, `Overlay`, `RoiManager`, and `Plot` expose informative `__repr__` and valid `_repr_svg_`."""
    display.install()

    rect = Roi(5, 10, 20, 15, type=RECTANGLE, name="box_1", stroke_color=(255, 0, 0))
    oval = Roi(30, 12, 16, 12, type=OVAL, stroke_color=(0, 255, 0), fill_color=(0, 128, 0))
    line = Roi(2, 2, 18, 18, type=LINE, bounds=(2.0, 2.0, 20.0, 20.0))
    poly = Roi(10, 10, 20, 20, type=POLYGON, xs=(10, 30, 20), ys=(10, 10, 30))
    pline = Roi(5, 5, 15, 15, type=POLYLINE, xs=(5, 12, 20), ys=(5, 18, 10))
    pts = Roi(4, 4, 10, 10, type=POINT, xs=(4, 9, 14), ys=(4, 8, 12))
    path = ShapePath([("M", 0.0, 0.0), ("L", 10.0, 0.0), ("L", 10.0, 10.0), ("Z",)])
    comp = Roi(2, 2, 10, 10, type=roi_module.COMPOSITE, shape=path)

    assert "Roi" in repr(rect) and "box_1" in repr(rect)

    for r in (rect, oval, line, poly, pline, pts, comp):
        svg = r._repr_svg_()
        root = ET.fromstring(svg)
        assert root.tag.endswith("svg")

    ovl = Overlay([rect, oval, line])
    ovl_svg = ovl._repr_svg_()
    assert ET.fromstring(ovl_svg).tag.endswith("svg")
    assert "Overlay (3)" in ovl_svg
    assert "Empty (0 ROIs)" in Overlay()._repr_svg_()

    rm = RoiManager()
    assert "count=0" in repr(rm)
    assert "Empty (0 ROIs)" in rm._repr_svg_()
    rm.add_roi(rect)
    rm.add_roi(poly)
    assert "count=2" in repr(rm)
    assert ET.fromstring(rm._repr_svg_()).tag.endswith("svg")

    plt = Plot("Profile", "Distance (um)", "Intensity", [0, 1, 2, 3], [10, 25, 15, 30])
    assert "Plot" in repr(plt) and "curves=1" in repr(plt)
    plt_svg = plt._repr_svg_()
    root_plt = ET.fromstring(plt_svg)
    assert root_plt.tag.endswith("svg")
    assert "Distance (um)" in plt_svg
    assert "Intensity" in plt_svg

    empty_plt = Plot("Blank", "X", "Y")
    assert "Empty Plot" in empty_plt._repr_svg_()


def test_image_plus_context_manager_and_numpy_array_protocol():
    """`ImagePlus` supports `with imp:` cleanup and NumPy 2.0 `__array__(dtype, copy)`."""
    arr = np.arange(12, dtype=np.uint16).reshape(3, 4)
    with ImagePlus.from_array("ctx.tif", arr) as imp:
        WindowManager.set_current_image(imp)
        assert WindowManager.current_image is imp

        # copy=None / np.asarray -> zero-copy view
        view = np.asarray(imp)
        assert view.shape == (3, 4)
        assert view.dtype == np.uint16
        assert np.shares_memory(view, arr)

        # copy=False -> zero-copy view when compatible
        no_copy = np.array(imp, copy=False)
        assert np.shares_memory(no_copy, arr)

        # copy=True -> isolated copy
        copied = np.array(imp, copy=True)
        assert not np.shares_memory(copied, arr)
        copied[0, 0] = 999
        assert arr[0, 0] == 0

        # dtype conversion with copy=None works; with copy=False raises ValueError
        f32 = np.asarray(imp, dtype=np.float32)
        assert f32.dtype == np.float32
        with pytest.raises(ValueError):
            imp.__array__(dtype=np.float32, copy=False)

    assert WindowManager.current_image is None

    # Stack shape and COLOR_RGB view
    stk = np.arange(2 * 3 * 4, dtype=np.uint8).reshape(2, 3, 4)
    stk_imp = ImagePlus.from_array("stk.tif", stk)
    stk_arr = np.asarray(stk_imp)
    assert stk_arr.shape == (2, 3, 4)
    assert np.shares_memory(stk_arr, stk)

    # Non-contiguous 5D hyperstack raises ValueError when copy=False forces flatten copy
    hyper = np.arange(2 * 3 * 2 * 4 * 5, dtype=np.uint8).reshape(2, 3, 2, 4, 5)
    non_contig = hyper[::-1, ::2, :, :, :]
    nc_imp = ImagePlus("nc.tif", non_contig)
    with pytest.raises(ValueError):
        nc_imp.__array__(copy=False)
    assert nc_imp.__array__(copy=True).shape == (2 * 2 * 2, 4, 5)

    # COLOR_RGB zero-copy view
    rgb = np.zeros((4, 5, 3), dtype=np.uint8)
    rgb[..., 0] = 10
    rgb[..., 1] = 20
    rgb[..., 2] = 30
    rgb_imp = ImagePlus.from_array("rgb.tif", pack_rgb(rgb), image_type=COLOR_RGB)
    rgb_view = np.array(rgb_imp, copy=False)
    assert rgb_view.shape == (4, 5, 3)
    assert rgb_view.dtype == np.uint8
    assert np.array_equal(rgb_view, rgb)
    assert np.shares_memory(rgb_view, rgb_imp.planes.array)

    # Virtual / non-ArrayPlanes refuses copy=False
    class _StubVirtual(PlaneSource):
        @property
        def shape(self):
            return (1, 2, 1, 4, 4)

        @property
        def dtype(self):
            return np.dtype(np.uint8)

        def plane(self, t, z, c):
            return np.full((4, 4), z + 1, dtype=np.uint8)

        def reshaped(self, nT, nZ, nC):
            return self

        def is_virtual(self):
            return True

    v_imp = ImagePlus("v.tif", _StubVirtual())
    with pytest.raises(ValueError):
        v_imp.__array__(copy=False)
    v_arr = np.asarray(v_imp)
    assert v_arr.shape == (2, 4, 4)
    assert np.all(v_arr[0] == 1) and np.all(v_arr[1] == 2)


def test_register_ipython_display_and_show_notebook(monkeypatch):
    """`register_ipython_display` wires MIME formatters and `show_notebook` handles fallbacks."""
    # Without IPython installed, register_ipython_display() returns False cleanly
    assert display.register_ipython_display(None) is False

    class _FakeFormatter:
        def __init__(self) -> None:
            self.registry: dict[type, object] = {}

        def for_type(self, cls, fn) -> None:
            self.registry[cls] = fn

    fake_ip = types.SimpleNamespace(
        display_formatter=types.SimpleNamespace(
            formatters={
                "text/html": _FakeFormatter(),
                "image/png": _FakeFormatter(),
                "image/svg+xml": _FakeFormatter(),
            }
        )
    )
    assert display.register_ipython_display(fake_ip) is True
    html_reg = fake_ip.display_formatter.formatters["text/html"].registry
    png_reg = fake_ip.display_formatter.formatters["image/png"].registry
    svg_reg = fake_ip.display_formatter.formatters["image/svg+xml"].registry
    assert ImagePlus in html_reg and ResultsTable in html_reg
    assert ImagePlus in png_reg
    assert {Roi, Overlay, RoiManager, Plot} <= set(svg_reg)

    imp = ImagePlus.from_array("nb.tif", np.arange(16, dtype=np.uint8).reshape(4, 4))
    assert "<div class=\"fijera-image-card\"" in html_reg[ImagePlus](imp)
    assert png_reg[ImagePlus](imp).startswith(b"\x89PNG\r\n\x1a\n")

    # Fallback show_notebook without IPython / ipywidgets
    res_static = display.show_notebook(imp, interactive=False, max_width=128)
    assert isinstance(res_static, str) and "nb.tif" in res_static
    res_fallback = display.show_notebook(imp, interactive=True, max_width=128)
    assert isinstance(res_fallback, str) and "nb.tif" in res_fallback

    # Fake IPython + ipywidgets scrubber
    shown_objs: list[object] = []

    class _FakeHTML:
        def __init__(self, data: str) -> None:
            self.data = data

    fake_ipython = types.ModuleType("IPython")
    fake_ipython.get_ipython = lambda: fake_ip
    fake_ipython_display = types.ModuleType("IPython.display")
    fake_ipython_display.HTML = _FakeHTML
    fake_ipython_display.display = lambda obj: shown_objs.append(obj)

    class _FakeSlider:
        def __init__(self, **kw) -> None:
            self.kw = kw
            self.value = kw["value"]

    class _FakeContainer:
        def __init__(self, children) -> None:
            self.children = children

    def _fake_interactive_output(fn, controls):
        kwargs = {k: slider.value for k, slider in controls.items()}
        return fn(**kwargs)

    fake_widgets = types.ModuleType("ipywidgets")
    fake_widgets.IntSlider = _FakeSlider
    fake_widgets.HBox = _FakeContainer
    fake_widgets.VBox = _FakeContainer
    fake_widgets.interactive_output = _fake_interactive_output

    monkeypatch.setitem(sys.modules, "IPython", fake_ipython)
    monkeypatch.setitem(sys.modules, "IPython.display", fake_ipython_display)
    monkeypatch.setitem(sys.modules, "ipywidgets", fake_widgets)

    had_pyside = "PySide6" in sys.modules
    stk_imp = ImagePlus.from_array("nb_stk.tif", np.zeros((2, 3, 2, 8, 8), dtype=np.uint8))
    panel = display.show_notebook(stk_imp, interactive=True, max_width=256)
    assert isinstance(panel, _FakeContainer)
    assert len(shown_objs) >= 1
    if not had_pyside:
        assert "PySide6" not in sys.modules
