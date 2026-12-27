"""Pure-offline, zero-Qt degenerate-input & analytical suite for ``pyfiji.ext.display``."""
from __future__ import annotations

import base64
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib

import numpy as np
import pytest

from pyfiji.ext import display
from pyfiji.ij1 import executer, menus, prefs, roi as roi_module
from pyfiji.ij1.color_processor import pack_rgb
from pyfiji.ij1.image_plus import (
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ImagePlus,
    PlaneSource,
)
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.plot import Plot
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import LINE, OVAL, POINT, POLYGON, POLYLINE, RECTANGLE, Roi
from pyfiji.ij1.roi_manager import RoiManager
from pyfiji.ij1.shape_roi import Path as ShapePath
from pyfiji.ij1.window_manager import WindowManager

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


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


def _assert_valid_png(png_bytes: bytes, expected_size: tuple[int, int] | None = None) -> None:
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    ihdr_len, ihdr_tag = struct.unpack(">I4s", png_bytes[8:16])
    assert ihdr_tag == b"IHDR" and ihdr_len == 13
    w, h, bit_depth, color_type = struct.unpack(">IIBB", png_bytes[16:26])
    assert bit_depth == 8 and color_type == 2
    if expected_size is not None:
        assert (w, h) == expected_size
    assert png_bytes.endswith(b"\x00\x00\x00\x00IEND\xaeB`\x82")
    # Collect IDAT chunks and verify zlib decompression matches scanlines.
    pos = 8
    idat = bytearray()
    while pos < len(png_bytes):
        clen, ctype = struct.unpack(">I4s", png_bytes[pos : pos + 8])
        cdata = png_bytes[pos + 8 : pos + 8 + clen]
        if ctype == b"IDAT":
            idat.extend(cdata)
        pos += 12 + clen
    raw = zlib.decompress(bytes(idat))
    assert len(raw) == h * (1 + w * 3)


# ---------------------------------------------------------------- zero-Qt
def test_zero_qt_subprocess():
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext import display\n"
        "from pyfiji.ij1.image_plus import ImagePlus\n"
        "from pyfiji.ij1.results_table import ResultsTable\n"
        "from pyfiji.ij1.roi import Roi\n"
        "display.install()\n"
        "imp = ImagePlus.from_array('z.tif', np.ones((4, 4), dtype=np.uint8))\n"
        "assert display.render_image_png(imp).startswith(b'\\x89PNG\\r\\n\\x1a\\n')\n"
        "assert 'fijera-image-card' in display.render_image_html(imp)\n"
        "assert 'fijera-results-card' in display.render_results_html(ResultsTable())\n"
        "assert '<svg' in display.render_roi_svg(Roi(0, 0, 2, 2))\n"
        "nb = display.show_notebook(imp)\n"
        "nb_html = nb if isinstance(nb, str) else nb._repr_html_()\n"
        "assert 'fijera-image-card' in nb_html\n"
        "bad = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.') "
        "or m == 'shiboken6' or m.startswith('shiboken6.') "
        "or m == 'pyfiji.ui' or m.startswith('pyfiji.ui.')]\n"
        "assert not bad, bad\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ----------------------------------------------------------- param validation
@pytest.mark.parametrize("bad", [0, -1, True, False, 1.5, float("nan"), float("inf"), "10"])
def test_invalid_max_width_and_max_rows_raise(bad):
    arr = np.ones((4, 4), dtype=np.uint8)
    with pytest.raises(ValueError):
        display.render_image_png(arr, max_width=bad)
    with pytest.raises(ValueError):
        display.render_image_html(arr, max_width=bad)
    with pytest.raises(ValueError):
        display.show_notebook(arr, max_width=bad)
    with pytest.raises(ValueError):
        display.render_results_html(ResultsTable(), max_rows=bad)


@pytest.mark.parametrize("bad", [39, 0, -5, True, False, 50.5, float("nan"), float("inf"), "100"])
def test_render_roi_svg_invalid_dimensions_raise(bad):
    roi = Roi(0, 0, 5, 5)
    with pytest.raises(ValueError):
        display.render_roi_svg(roi, width=bad)
    with pytest.raises(ValueError):
        display.render_roi_svg(roi, height=bad)


@pytest.mark.parametrize("bad_slice", [True, False, 1.5, float("nan"), float("inf")])
def test_invalid_slice_or_frame_type_raises(bad_slice):
    imp = ImagePlus.from_array("s.tif", np.zeros((2, 3, 1, 4, 4), dtype=np.uint8))
    with pytest.raises(ValueError):
        display.render_image_png(imp, slice_z=bad_slice)
    with pytest.raises(ValueError):
        display.render_image_png(imp, frame_t=bad_slice)
    with pytest.raises(ValueError):
        display.render_image_html(np.zeros((4, 4)), slice_z=bad_slice)


@pytest.mark.parametrize("idx", [-1, 2, 99])
def test_out_of_range_slice_or_frame_raises(idx):
    imp = ImagePlus.from_array("s.tif", np.zeros((2, 2, 1, 4, 4), dtype=np.uint8))
    with pytest.raises(IndexError):
        display.render_image_png(imp, slice_z=idx)
    with pytest.raises(IndexError):
        display.render_image_png(imp, frame_t=idx)


@pytest.mark.parametrize("bad_rt", [None, {}, [], "table", 123])
def test_render_results_html_wrong_type_raises(bad_rt):
    with pytest.raises(TypeError):
        display.render_results_html(bad_rt)


@pytest.mark.parametrize("bad_obj", [None, 123, "abc", b"abc", {}, np.zeros((2, 2))])
def test_render_roi_svg_wrong_type_raises(bad_obj):
    with pytest.raises(TypeError):
        display.render_roi_svg(bad_obj)


# --------------------------------------------------- empty & degenerate arrays
@pytest.mark.parametrize(
    "bad_arr",
    [
        np.zeros((0, 0), dtype=np.uint8),
        np.zeros((0, 4), dtype=np.uint8),
        np.zeros((4, 0), dtype=np.uint8),
        np.zeros((0, 4, 4), dtype=np.float32),
        np.zeros(4, dtype=np.float32),
        np.zeros((1, 1, 1, 1, 4, 4), dtype=np.uint8),
    ],
    ids=["0x0", "0x4", "4x0", "0x4x4", "1d", "6d"],
)
def test_empty_or_invalid_ndim_arrays_raise(bad_arr):
    with pytest.raises(ValueError):
        display.render_image_png(bad_arr)
    with pytest.raises(ValueError):
        display.render_image_html(bad_arr)


def test_empty_or_oob_channels_raise():
    imp = ImagePlus.from_array("c.tif", np.zeros((1, 1, 2, 4, 4), dtype=np.uint8))
    with pytest.raises(ValueError):
        display.render_image_png(imp, channels=[])
    with pytest.raises(IndexError):
        display.render_image_png(imp, channels=[2])


@pytest.mark.parametrize("shape", [(1, 1), (1, 8), (8, 1), (6, 6)])
@pytest.mark.parametrize(
    "dtype,itype",
    [(np.uint8, GRAY8), (np.uint16, GRAY16), (np.float32, GRAY32)],
)
def test_1x1_1xn_nx1_and_constant_imageplus(shape, dtype, itype):
    arr = np.full(shape, 42, dtype=dtype)
    imp = ImagePlus.from_array("const.tif", arr, image_type=itype)
    png = display.render_image_png(imp, max_width=16)
    _assert_valid_png(png, expected_size=(shape[1], shape[0]))
    card = display.render_image_html(imp, max_width=16)
    assert "fijera-image-card" in card
    assert "<svg " in card


def test_1x1_color_rgb_and_zero_array():
    rgb = np.array([[[10, 20, 30]]], dtype=np.uint8)
    imp = ImagePlus.from_array("rgb1.tif", pack_rgb(rgb), image_type=COLOR_RGB)
    _assert_valid_png(display.render_image_png(imp), expected_size=(1, 1))
    assert "24-bit RGB" in display.render_image_html(imp)

    zero = np.zeros((4, 4), dtype=np.float64)
    _assert_valid_png(display.render_image_png(zero), expected_size=(4, 4))
    assert "Range [0, 0]" in display.render_image_html(zero)


@pytest.mark.parametrize(
    "arr",
    [
        np.full((4, 4), np.nan, dtype=np.float64),
        np.full((4, 4), np.inf, dtype=np.float64),
        np.full((4, 4), -np.inf, dtype=np.float64),
        np.array([[np.nan, np.inf], [-np.inf, 5.0]], dtype=np.float64),
        np.full((4, 4), 1e-308, dtype=np.float64),
        np.array([[-1e300, 1e300], [0.0, 1e-300]], dtype=np.float64),
    ],
    ids=["all_nan", "all_posinf", "all_neginf", "mixed_nonfinite", "subnormal", "huge_span"],
)
def test_nonfinite_subnormal_and_huge_arrays_no_warnings(arr):
    png = display.render_image_png(arr)
    _assert_valid_png(png, expected_size=(arr.shape[1], arr.shape[0]))
    html_card = display.render_image_html(arr)
    assert "fijera-image-card" in html_card
    b64_part = html_card.split("data:image/png;base64,", 1)[1].split('"', 1)[0]
    _assert_valid_png(base64.b64decode(b64_part))


# ---------------------------------------------- ResultsTable & SVG degenerates
def test_results_table_degenerate_and_xss_escaping():
    rt = ResultsTable()
    assert "No rows" in display.render_results_html(rt)

    rt.increment_counter()
    rt.add_label("<script>alert(1)</script>")
    rt.add_value("Col<A>", float("nan"))
    rt.add_value("ColB", float("inf"))
    rt.increment_counter()
    rt.add_label("row2")
    rt.add_value("Col<A>", 1e-300)
    rt.add_value("ColB", 1e300)

    out = display.render_results_html(rt, max_rows=1)
    assert "<script>" not in out
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in out
    assert "Col&lt;A&gt;" in out
    assert "showing first 1 of 2" in out


def test_roi_and_plot_degenerate_svg_valid_xml():
    assert "Empty (0 ROIs)" in display.render_roi_svg([])
    assert "Empty (0 ROIs)" in display.render_roi_svg(Overlay())
    assert "Empty (0 ROIs)" in display.render_roi_svg(RoiManager())

    zero_rect = Roi(5, 5, 0, 0, type=RECTANGLE, name="z<1>")
    zero_oval = Roi(5, 5, 0, 0, type=OVAL)
    zero_line = Roi(5, 5, 0, 0, type=LINE, bounds=(5.0, 5.0, 5.0, 5.0))
    empty_poly = Roi(1, 1, 0, 0, type=POLYGON, xs=(), ys=())
    empty_pline = Roi(1, 1, 0, 0, type=POLYLINE, xs=(), ys=())
    single_pt = Roi(2, 3, 0, 0, type=POINT, xs=(2,), ys=(3,))
    empty_comp = Roi(0, 0, 4, 4, type=roi_module.COMPOSITE, shape=ShapePath([]))
    huge_rect = Roi(0, 0, 10, 10, type=RECTANGLE, bounds=(-1e300, -1e300, 2e300, 2e300))

    for obj in (zero_rect, zero_oval, zero_line, empty_poly, empty_pline, single_pt, empty_comp, huge_rect):
        svg = display.render_roi_svg(obj)
        root = ET.fromstring(svg)
        assert root.tag.endswith("svg")
        assert "nan" not in svg.lower()

    # Plot degenerate cases: empty, NaN/Inf, single point, hidden curve, huge span
    p_empty = Plot("P<0>", "X", "Y")
    assert "Empty Plot" in display.render_roi_svg(p_empty)

    p_nan = Plot("NaNPlot", "X", "Y", [0.0, float("nan"), 2.0], [1.0, 2.0, float("inf")])
    assert ET.fromstring(display.render_roi_svg(p_nan)).tag.endswith("svg")

    p_const = Plot("Single", "X", "Y", [3.0], [7.0])
    svg_const = display.render_roi_svg(p_const)
    assert ET.fromstring(svg_const).tag.endswith("svg")
    assert "nan" not in svg_const.lower()

    p_huge = Plot("Huge", "X", "Y", [-1e38, 1e38], [-1e38, 1e38])
    svg_huge = display.render_roi_svg(p_huge)
    assert ET.fromstring(svg_huge).tag.endswith("svg")
    assert "nan" not in svg_huge.lower()

    # Also test PlotObject with float64 extremes [-1e300, 1e300] directly in render_roi_svg
    p_f64 = Plot("Huge64", "X", "Y", [0.0, 1.0], [0.0, 1.0])
    p_f64.all_plot_objects[0].x_values = np.array([-1e300, 1e300], dtype=np.float64)
    p_f64.all_plot_objects[0].y_values = np.array([-1e300, 1e300], dtype=np.float64)
    svg_f64 = display.render_roi_svg(p_f64)
    assert ET.fromstring(svg_f64).tag.endswith("svg")
    assert "nan" not in svg_f64.lower()


# -------------------------------------------- Virtual-stack O(1) & analytical
def test_virtual_stack_strict_o1_slice_access():
    class _CountingVirtualPlanes(PlaneSource):
        def __init__(self, n_t: int, n_z: int, n_c: int, h: int, w: int) -> None:
            self._shape = (n_t, n_z, n_c, h, w)
            self.reads: list[tuple[int, int, int]] = []

        @property
        def shape(self):
            return self._shape

        @property
        def dtype(self):
            return np.dtype(np.uint16)

        def plane(self, t: int, z: int, c: int) -> np.ndarray:
            self.reads.append((t, z, c))
            return np.full(self._shape[3:], (t + 1) * 100 + z + c, dtype=np.uint16)

        def reshaped(self, nT: int, nZ: int, nC: int) -> PlaneSource:
            return self

        def is_virtual(self) -> bool:
            return True

    spy = _CountingVirtualPlanes(n_t=20, n_z=50, n_c=3, h=8, w=8)
    imp = ImagePlus("huge_virtual.tif", spy, image_type=GRAY16)

    png = display.render_image_png(imp, slice_z=37, frame_t=14, channels=[1])
    _assert_valid_png(png, expected_size=(8, 8))
    assert spy.reads == [(14, 37, 1)]

    spy.reads.clear()
    html_card = display.render_image_html(imp, slice_z=37, frame_t=14, channels=[1])
    assert "virtual" in html_card
    assert "z=38/50, t=15/20" in html_card
    assert set(spy.reads) == {(14, 37, 1)} and len(spy.reads) == 2


def test_analytical_resize_proportions_and_install_idempotency():
    arr = np.linspace(0.0, 255.0, 100 * 400, dtype=np.float32).reshape(100, 400)
    png = display.render_image_png(arr, max_width=50)
    # 100 * (50 / 400) = 12.5 -> round(12.5) == 12
    _assert_valid_png(png, expected_size=(50, 12))

    # Tall skinny image resized to max_width=1 keeps height >= 1
    tall = np.arange(20, dtype=np.uint8).reshape(10, 2)
    _assert_valid_png(display.render_image_png(tall, max_width=1), expected_size=(1, 5))

    # install() idempotency and zero invented commands
    before = dict(executer.COMMANDS)
    assert display.install(menus) == []
    assert display.install(menus) == []
    assert executer.COMMANDS == before
