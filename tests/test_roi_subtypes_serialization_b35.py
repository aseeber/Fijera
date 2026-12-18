"""Proof tests for Batch 35 B35-2: ROI subtypes, full .roi serialization, and 7 callers."""
from __future__ import annotations

import ast
import io
import pathlib
import struct

import numpy as np
import pytest

from pyfiji.ij1 import (
    arrow as arrow_mod,
    arrow_tool_options,
    colors,
    duplicator,
    file_saver,
    image_roi,
    macro,
    opener,
    overlay_commands,
    point_tool_options,
    prefs,
    recorder,
    resizer,
    roi as roi_mod,
    roi_decoder,
    roi_encoder,
    roi_properties,
    roi_scaler,
    shape_roi,
    straightener,
    text_panel,
    text_window,
    toolbar,
    xy_reader,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_IJ1 = REPO_ROOT / "src" / "pyfiji" / "ij1"


def _reset_windows() -> None:
    WindowManager.reset()


@pytest.fixture(autouse=True)
def _clean_b35_state():
    saved_roi_color = roi_mod.ROI_COLOR
    roi_mod.set_color((255, 255, 0))
    toolbar.set_tool(toolbar.RECTANGLE)
    toolbar.oval_type = toolbar.OVAL_ROI
    toolbar.set_background_color((255, 255, 255))
    toolbar.set_foreground_color((0, 0, 0))
    duplicator.reset_statics()
    macro.set_options(None)
    macro.reset_abort()
    macro.batch_mode = False
    IJ._macro_running = False
    text_window.show_listener = None
    recorder.recording = False
    recorder.instance = None
    recorder.text_area = None
    recorder.script_output = False
    recorder.command_name = None
    point_tool_options._defaults_loaded = False
    point_tool_options._default_type = 0
    point_tool_options._default_size = 1
    point_tool_options._default_counter = 0
    arrow_tool_options._defaults_loaded = False
    arrow_tool_options._default_style = 0
    arrow_tool_options._default_width = 2.0
    arrow_tool_options._default_head_size = 10.0
    arrow_tool_options._default_double_headed = False
    arrow_tool_options._default_outline = False
    prev_keep_arrow = prefs.keep_arrow_selections
    prefs.keep_arrow_selections = False
    IJ.logs.clear()
    _reset_windows()
    yield
    prefs.keep_arrow_selections = prev_keep_arrow
    macro.set_options(None)
    macro.reset_abort()
    macro.batch_mode = False
    IJ._macro_running = False
    text_window.show_listener = None
    recorder.recording = False
    recorder.instance = None
    recorder.text_area = None
    recorder.script_output = False
    recorder.command_name = None
    IJ.logs.clear()
    _reset_windows()
    roi_mod.set_color(saved_roi_color)


def _refusing_defs(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: set[str] = set()

    class _Visitor(ast.NodeVisitor):
        def __init__(self):
            self.stack: list[str] = []

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

        def visit_Raise(self, node: ast.Raise) -> None:
            if not self.stack or node.exc is None:
                return
            exc = node.exc
            name = None
            if isinstance(exc, ast.Call):
                if isinstance(exc.func, ast.Name):
                    name = exc.func.id
                elif isinstance(exc.func, ast.Attribute):
                    name = exc.func.attr
            elif isinstance(exc, ast.Name):
                name = exc.id
            if name == "NotTranscribed":
                out.add(self.stack[-1])

    _Visitor().visit(tree)
    return out


# ---------------------------------------------------------------------------
# 1. Refusal-count ratchet across all 17 source modules in B35-2
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "rel_name, expected",
    [
        ("file_saver.py", set()),
        ("image_roi.py", set()),
        # W1 (batch 2026-12-09) built `get_group_color`, so `roi.py` holds no raise at all.
        ("roi.py", set()),
        ("shape_roi.py", set()),
        ("roi_decoder.py", set()),
        ("roi_encoder.py", set()),
        ("duplicator.py", set()),
        ("straightener.py", set()),
        ("resizer.py", set()),
        # W2-3 built `RoiScaler.scale`; `_scale_text` is the arm left refusing.
        ("roi_scaler.py", {"_scale_text"}),
        ("roi_properties.py", set()),
        ("point_tool_options.py", set()),
        ("arrow_tool_options.py", set()),
        ("xy_reader.py", set()),
    ],
)
def test_refusing_defs_match_b35_2_targets(rel_name: str, expected: set[str]):
    assert _refusing_defs(SRC_IJ1 / rel_name) == expected


def test_targeted_arms_in_macro_overlay_and_recorder_have_no_refusal():
    assert "_delete_after_add" not in _refusing_defs(SRC_IJ1 / "overlay_commands.py")
    assert "_record_4_ints" not in _refusing_defs(SRC_IJ1 / "recorder.py")
    src = (SRC_IJ1 / "macro_builtins_roi_color.py").read_text(encoding="utf-8")
    idx = src.index('if name == "getPointPosition":')
    nxt = src.index('if name == "setFontSize":')
    assert "NotTranscribed" not in src[idx:nxt]


# ---------------------------------------------------------------------------
# 2. FileSaver.serialize & ImageRoi serialization
# ---------------------------------------------------------------------------


def test_file_saver_serialize_and_image_roi_round_trip():
    arr = np.arange(24, dtype=np.uint8).reshape(4, 6)
    imp = ImagePlus.from_array("ser_test", arr, image_type=GRAY8)
    imp.roi = roi_mod.Roi(1, 1, 3, 2)
    raw = file_saver.FileSaver(imp).serialize()
    assert raw is not None and raw[:2] in (b"MM", b"II")
    reopened = opener.open_tiff_stream(io.BytesIO(raw), "ser_test")
    np.testing.assert_array_equal(reopened.processor().pixels, arr)
    assert reopened.roi == roi_mod.Roi(1, 1, 3, 2)

    plane = Plane(pixels=arr, image_type=GRAY8)
    ir = image_roi.new(5, 7, plane)
    image_roi.set_opacity(ir, 0.5)
    ir.name = "sub"
    ser_bytes = image_roi.get_serialized_image(ir)
    assert ser_bytes is not None and len(ser_bytes) > 64

    blob = roi_encoder.save_as_byte_array(ir)
    decoded = roi_decoder.decode(blob)
    assert decoded.subtype == roi_decoder.SUBTYPE_IMAGE
    assert (decoded.x, decoded.y, decoded.width, decoded.height) == (5, 7, 6, 4)
    assert decoded.name == "sub"
    assert abs(image_roi.get_opacity(decoded) - (int(0.5 * 255) / 255.0)) < 1e-6
    np.testing.assert_array_equal(decoded.processor.pixels, arr)


def test_file_saver_serialize_returns_none_for_virtual_stack(monkeypatch):
    imp = ImagePlus.from_array("virt", np.zeros((2, 4, 4), dtype=np.uint8), image_type=GRAY8)
    monkeypatch.setattr(imp.planes, "is_virtual", lambda: True)
    assert file_saver.FileSaver(imp).serialize() is None


# ---------------------------------------------------------------------------
# 3. Roi subtypes, Glasbey group colors, and non-AA geometry arms
# ---------------------------------------------------------------------------


def test_get_group_color_falls_back_to_roi_color_when_no_install_has_the_lut():
    """ADR 0017 held the shape when this refused and still holds it now it runs.

    W1 (batch 2026-12-09) built `Roi.getGroupColor` (`Roi.java:1900-1918`). The palette
    belongs to a Fiji *install*, so with no `luts/Glasbey.lut` on disk both spellings miss,
    `IJ.log` says *"LUT not found"*, and the answer is `ROI_COLOR` — the same thing `:1902`
    gives group 0. No colour is invented and nothing is read out of somebody's `Fiji.app`.
    """
    from pyfiji.ij1.ij import IJ

    roi_mod._glasbey_lut = None
    IJ.logs.clear()
    assert roi_mod.get_group_color(0) == roi_mod.ROI_COLOR
    assert IJ.logs == [], "group 0 never reaches the loader (:1903)"
    try:
        assert roi_mod.get_group_color(3) == roi_mod.ROI_COLOR
        assert len(IJ.logs) == 1
        assert IJ.logs[0].startswith("LUT not found: ")
        assert IJ.logs[0].endswith("glasbey.lut")
    finally:
        roi_mod._glasbey_lut = None


def test_ellipse_arrow_point_and_polygon_factories():
    el = roi_mod.make_ellipse_roi(2.0, 3.0, 20.0, 14.0, 0.5)
    assert el.subtype == roi_decoder.SUBTYPE_ELLIPSE
    assert el.type == roi_mod.FREEROI
    assert len(el.xs) == 72
    p0, p1, p2, p3, ratio = roi_mod.get_ellipse_params(el)
    assert ratio == pytest.approx(0.5)
    assert p0 == pytest.approx(2.0, abs=1e-4)
    assert p1 == pytest.approx(3.0, abs=1e-4)
    assert p2 == pytest.approx(20.0, abs=1e-4)
    assert p3 == pytest.approx(14.0, abs=1e-4)

    arr = roi_mod.make_arrow_roi(2.0, 3.0, 20.0, 31.0, style=1, head_size=12.0, stroke_width=2.0)
    assert arr.is_arrow is True
    assert arr.type == roi_mod.LINE
    old_box = (arr.x, arr.y, arr.width, arr.height)
    arr.set_double_headed(True)
    arr.set_outline(True)
    arr.set_head_size(5.0)
    arr.set_style(arrow_mod.NOTCHED)
    arr.set_stroke_width(4.0)
    assert (arr.x, arr.y, arr.width, arr.height) != old_box

    pt = roi_mod.make_point_roi([1.5, 4.5, 7.5], [2.5, 5.5, 8.5], point_type=2, point_size=4, show_labels=True)
    assert pt.get_point_type() == 2
    assert pt.get_size() == 4
    assert pt.get_show_labels() is True
    pt.set_counters([1 | (2 << 8), 0 | (5 << 8), 3 | (2 << 8)])
    assert pt.get_position() == roi_mod.POINTWISE_POSITION
    assert pt.get_point_position(0) == 2
    assert pt.get_point_position(1) == 5
    assert pt.get_counters() == [1 | (2 << 8), 0 | (5 << 8), 3 | (2 << 8)]

    assert roi_mod.from_polygon_points([1, 2], [1, 2], roi_mod.POLYGON) is None
    assert roi_mod.from_polygon_points([1, 1, 1], [1, 2, 3], roi_mod.POLYGON) is None
    assert roi_mod.from_polygon_points([1, 4, 4], [1, 1, 5], roi_mod.POLYGON) is not None


def test_roi_non_aa_arms_float_polygon_mask_inverse_and_line_handles():
    ov = roi_mod.Roi(2, 3, 10, 8, type=roi_mod.OVAL)
    ox, oy = ov.float_polygon()
    assert len(ox) > 4 and len(ox) == len(oy)

    rr = roi_mod.Roi(2, 2, 12, 10, type=roi_mod.RECTANGLE, corner_diameter=6)
    rx, _ry = rr.float_polygon()
    assert len(rx) > 4
    rmask = roi_mod.get_mask(rr)
    assert rmask.shape == (10, 12)
    assert rmask[0, 0] == 0 and rmask[5, 6] == 255

    imp = ImagePlus.from_array("inv", np.zeros((16, 16), dtype=np.uint8), image_type=GRAY8)
    inv_rr = rr.get_inverse(imp)
    assert inv_rr is not None
    inv_mask = roi_mod.get_mask(inv_rr)
    assert inv_mask[0, 0] == 255

    # Line handles at 3 thresholds (>150, >50, <=50)
    calls = []

    class _FakePainter:
        def set_color(self, c):
            calls.append(("color", c))

        def set_antialias(self, b):
            pass

        def draw_line(self, x1, y1, x2, y2):
            pass

        def fill_rect(self, x, y, w, h):
            calls.append(("fill", x, y, w, h))

    for length, expected_outer in ((200.0, 7), (80.0, 5), (20.0, 3)):
        calls.clear()
        ln = roi_mod.line_roi(0.0, 0.0, length, 0.0)
        roi_mod._draw_line_roi(_FakePainter(), ln, 0, 0, ln.width, ln.height, 1.0, show_handles=True)
        fills = [c[3] for c in calls if c[0] == "fill"]
        assert expected_outer in fills


# ---------------------------------------------------------------------------
# 4. ShapeRoi extensions (curves, arrays, get_length, WIND_NON_ZERO)
# ---------------------------------------------------------------------------


def test_shape_roi_curves_arrays_length_and_non_zero_winding():
    p = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    p.move_to(0.0, 0.0)
    p.quad_to(5.0, 10.0, 10.0, 0.0)
    p.curve_to(10.0, -5.0, 0.0, -5.0, 0.0, 0.0)
    p.close_path()
    sr = shape_roi.new(p)
    arr = shape_roi.get_shape_as_array(sr)
    sr2 = shape_roi.from_array(arr)
    assert sr2.type == roi_mod.COMPOSITE
    assert shape_roi.get_shape_as_array(sr2) == arr

    xp, yp, n = shape_roi.get_float_polygon(sr, shape_roi.FLATNESS, False, False, True)
    assert n > 10 and len(xp) == len(yp)
    assert shape_roi.get_length(sr) > 20.0

    # Curved subpath parses into FREEROI under ONE_ROI
    rois: list = []
    shape_roi.parse_path(sr, shape_roi.ONE_ROI, rois)
    assert len(rois) == 1 and rois[0].type == roi_mod.FREEROI

    # Line subpath parses through create_roi LINE
    lp = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    lp.move_to(2.0, 3.0)
    lp.line_to(12.0, 3.0)
    lsr = shape_roi.new(lp)
    made = shape_roi.shape_to_roi(lsr)
    assert made.type == roi_mod.LINE
    assert roi_mod.line_ends(made) == (2.0, 3.0, 12.0, 3.0)

    # WIND_NON_ZERO: same-direction overlap stays filled, opposite-direction inner square is hole
    nz = shape_roi.Path(winding=shape_roi.WIND_NON_ZERO)
    nz.append_polygon([0.0, 12.0, 12.0, 0.0], [0.0, 0.0, 12.0, 12.0], 4)  # CW in screen coords
    nz.append_polygon([2.0, 2.0, 10.0, 10.0], [2.0, 10.0, 10.0, 2.0], 4)  # CCW hole
    nz_roi = shape_roi.new(nz)
    mask = shape_roi.get_mask(nz_roi)
    assert mask[1, 1] == 255
    assert mask[6, 6] == 0

    imp = ImagePlus.from_array("nz", np.zeros((14, 14), dtype=np.uint8), image_type=GRAY8)
    inv_nz = nz_roi.get_inverse(imp)
    assert inv_nz is not None


# ---------------------------------------------------------------------------
# 5. RoiDecoder + RoiEncoder reference round-trips & >65535 handling
# ---------------------------------------------------------------------------


def test_roi_encoder_decoder_reference_blobs():
    ref_path = REPO_ROOT / "docs" / "wayfinder" / "roi-encoder-reference.tsv"
    lines = ref_path.read_text(encoding="utf-8").splitlines()
    exact_checked = 0
    for line in lines[1:]:
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        name, hex_str = cols[1], cols[5]
        blob = bytes.fromhex(hex_str)
        if name in ("fillalpha", "textbold", "rotrect"):
            continue
        decoded = roi_decoder.decode(blob)
        reencoded = roi_encoder.save_as_byte_array(decoded)
        assert reencoded == blob, f"{name} mismatch"
        exact_checked += 1
    assert exact_checked == 32

    # rotrect constructed from factory matches rotrect reference byte-for-byte
    rotrect_hex = next(l.split("\t")[5] for l in lines[1:] if l.split("\t")[1] == "rotrect")
    rr = roi_mod.make_rotated_rect_roi(2, 3, 20, 14, 6)
    assert roi_encoder.save_as_byte_array(rr) == bytes.fromhex(rotrect_hex)


def test_roi_encoder_over_65535_coordinates():
    n = 65540
    # Polygon > 65535 converts to ShapeRoi (non-zero SHAPE_ROI_SIZE)
    xs = tuple(10 + (i % 100) for i in range(n))
    ys = tuple(10 + (i // 100) for i in range(n))
    poly = roi_mod.Roi(10, 10, 100, 660, type=roi_mod.POLYGON, xs=xs, ys=ys)
    poly_blob = roi_encoder.save_as_byte_array(poly)
    assert struct.unpack_from(">i", poly_blob, roi_decoder.SHAPE_ROI_SIZE)[0] > 0

    # PointRoi > 65535 writes SIZE int and decodes back
    pt = roi_mod.make_point_roi(xs, ys)
    pt_blob = roi_encoder.save_as_byte_array(pt)
    assert struct.unpack_from(">H", pt_blob, roi_decoder.N_COORDINATES)[0] == 0
    assert struct.unpack_from(">i", pt_blob, roi_decoder.SIZE)[0] == n
    pt_dec = roi_decoder.decode(pt_blob)
    assert len(pt_dec.xs) == n


# ---------------------------------------------------------------------------
# 6. Duplicator, Straightener, Resizer, RoiScaler
# ---------------------------------------------------------------------------


def test_duplicator_and_straightener_rotated_rect():
    macro.batch_mode = True
    arr = np.arange(32 * 32, dtype=np.uint8).reshape(32, 32)
    imp = ImagePlus.from_array("rr_src", arr, image_type=GRAY8)
    imp.show()
    rr = roi_mod.make_rotated_rect_roi(4.0, 16.0, 24.0, 16.0, 6.0)
    imp.set_roi(rr)

    macro.set_options("title=straight1")
    out = duplicator.Duplicator().run_command("")
    assert out is not None
    assert (out.width, out.height) == (20, 6)
    assert imp.roi == rr

    macro.set_options("title=straight2")
    straightener.Straightener().run("")
    assert WindowManager.current_image.width == 20
    assert WindowManager.current_image.height == 6


def test_resizer_clips_out_of_bounds_roi_and_roi_scaler_arms():
    arr = np.zeros((20, 20), dtype=np.uint8)
    imp = ImagePlus.from_array("clip_src", arr, image_type=GRAY8)
    imp.roi = roi_mod.Roi(-5, 2, 10, 8, type=roi_mod.OVAL)
    WindowManager.set_temp_current_image(imp)
    macro.set_options("")
    resizer.Resizer().run("crop")
    assert imp.width == 5 and imp.height == 8

    # RoiScaler: ShapeRoi, centered, LINE/Arrow/POINT, ImageRoi, non-integral polygon, and #18 TextRoi refusal
    p = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    p.append_polygon([2.0, 6.0, 6.0, 2.0], [2.0, 2.0, 6.0, 6.0], 4)
    sr = shape_roi.new(p)
    scaled_sr = roi_scaler.scale(sr, 2.0, 2.0, False)
    assert scaled_sr.bounds_rect() == (4, 4, 8, 8)

    rect = roi_mod.Roi(4, 4, 4, 4)
    centered_rect = roi_scaler.scale(rect, 2.0, 2.0, True)
    assert centered_rect.bounds_rect() == (2, 2, 8, 8)

    ar = roi_mod.make_arrow_roi(2.0, 3.0, 8.0, 3.0)
    scaled_ar = roi_scaler.scale(ar, 2.0, 2.0, False)
    assert scaled_ar.is_arrow and roi_mod.line_ends(scaled_ar) == (4.0, 6.0, 16.0, 6.0)

    pt = roi_mod.make_point_roi([2.0, 4.0], [3.0, 5.0], point_type=2, point_size=3)
    scaled_pt = roi_scaler.scale(pt, 1.5, 2.0, False)
    assert scaled_pt.type == roi_mod.POINT and scaled_pt.xs == (3.0, 6.0)

    ir = image_roi.new(2, 3, Plane(pixels=np.zeros((4, 6), dtype=np.uint8), image_type=GRAY8))
    scaled_ir = roi_scaler.scale(ir, 2.0, 2.0, False)
    assert scaled_ir.subtype == roi_decoder.SUBTYPE_IMAGE
    assert (scaled_ir.x, scaled_ir.y, scaled_ir.width, scaled_ir.height) == (4, 6, 12, 8)

    non_int = roi_scaler.scale(roi_mod.Roi(1, 1, 3, 3), 1.5, 1.5, False)
    assert non_int.sub_pixel and non_int.xs[0] == pytest.approx(1.5)

    txt = roi_mod.Roi(1, 1, 10, 10, subtype=roi_decoder.SUBTYPE_TEXT, text="hi")
    with pytest.raises(NotTranscribed, match="scaleText"):
        roi_scaler.scale(txt, 2.0, 2.0, False)


# ---------------------------------------------------------------------------
# 7. Downstream callers: roi_properties, point/arrow options, xy_reader,
#    macro getPointPosition, overlay_commands brushRoi, recorder makeArrow
# ---------------------------------------------------------------------------


def test_roi_properties_point_type_size_and_listings():
    class _StubTextWin:
        def __init__(self, title, headings, lines):
            self._title = title
            self.tp = text_panel.TextPanel(title)
            if headings:
                self.tp.set_column_headings(headings)
            if lines:
                self.tp.append(lines)
            WindowManager.add_window(self)

        def get_title(self):
            return self._title

        def get_text_panel(self):
            return self.tp

        def set_column_headings(self, h):
            self.tp.set_column_headings(h)

        def update_display(self):
            pass

        def scroll_to_top(self):
            pass

    text_window.show_listener = lambda t, h, lines, w, hh: _StubTextWin(t, h, lines)
    imp = ImagePlus.from_array("pts", np.zeros((20, 20), dtype=np.uint8), image_type=GRAY8)
    pt = roi_mod.make_point_roi([2.0, 6.0], [3.0, 7.0], point_type=0, point_size=1)
    pt.properties = "key1: val1\n"
    imp.set_roi(pt)

    macro.set_options(
        "name=p1 position=none group=none stroke=yellow point=Cross size=Large "
        "list"
    )
    rp = roi_properties.RoiProperties("Properties... ", imp, pt)
    assert rp.show_dialog() is True
    assert pt.get_point_type() == 1
    assert pt.get_size() == 3
    assert "XY_pts" in WindowManager.get_non_image_titles()
    rp._list_properties(pt)
    assert "Properties" in WindowManager.get_non_image_titles()


def test_point_tool_options_and_arrow_tool_options():
    macro.batch_mode = True
    imp = ImagePlus.from_array("opts", np.zeros((20, 20), dtype=np.uint8), image_type=GRAY8)
    pt = roi_mod.make_point_roi([4.0], [5.0])
    ov_pt = roi_mod.make_point_roi([8.0], [9.0])
    imp.set_roi(pt)
    imp.overlay = (ov_pt,)
    imp.show()

    IJ._macro_running = True
    # First toggle "Label points" off then back on so update_labels fires for overlay
    macro.set_options("type=Dot color=Red size=Large")
    point_tool_options.PointToolOptions().run("")
    assert ov_pt.get_show_labels() is False
    macro.set_options("type=Dot color=Red size=Large label")
    point_tool_options.PointToolOptions().run("")
    IJ._macro_running = False
    assert pt.get_point_type() == 2
    assert pt.get_size() == 3
    assert pt.stroke_color == colors.RED
    assert pt.get_show_labels() is True
    assert ov_pt.get_show_labels() is True

    ar = roi_mod.make_arrow_roi(2.0, 2.0, 15.0, 2.0)
    imp.set_roi(ar)
    macro.set_options("width=4 size=16 color=Red style=Notched outline double keep")
    arrow_tool_options.ArrowToolOptions().run("")
    assert ar.stroke_width == 4.0
    assert ar.get_head_size() == 16.0
    assert ar.get_style() == arrow_mod.NOTCHED
    assert ar.get_outline() is True
    assert ar.get_double_headed() is True


def test_xy_reader_loads_polygon_and_opens_blank_image(tmp_path):
    macro.batch_mode = True
    xy_file = tmp_path / "poly.txt"
    xy_file.write_text("2.5 3.5\n22.5 3.5\n12.5 18.5\n", encoding="utf-8")
    macro.set_options(f"open=[{xy_file}]")
    xy_reader.XY_Reader().run("")
    imp = WindowManager.current_image
    assert imp is not None
    assert imp.roi is not None and imp.roi.sub_pixel is True
    assert imp.roi.xs == pytest.approx((2.5, 22.5, 12.5))


def test_macro_get_point_position_overlay_brush_and_recorder_arrow():
    macro.batch_mode = True
    imp = ImagePlus.from_array("mac", np.zeros((20, 20), dtype=np.uint8), image_type=GRAY8)
    pt = roi_mod.make_point_roi([2.0, 4.0], [3.0, 5.0])
    pt.set_counters([0 | (4 << 8), 1 | (7 << 8)])
    imp.set_roi(pt)
    imp.show()

    assert Interpreter().run_with_argument('return "" + Roi.getPointPosition(1);', None) == "7"

    comp = shape_roi.new(shape_roi.Path())
    toolbar.set_tool(toolbar.RECTANGLE)
    assert overlay_commands._delete_after_add(comp) is False
    toolbar.set_tool_by_name("brush")
    assert overlay_commands._delete_after_add(comp) is True

    class _Buf:
        def __init__(self):
            self.chunks: list[str] = []

        def append(self, text: str):
            self.chunks.append(text)

        def get_text(self) -> str:
            return "".join(self.chunks)

    buf = _Buf()
    recorder.recording = True
    recorder.instance = object()
    recorder.text_area = buf
    ar = roi_mod.make_arrow_roi(
        2.0, 3.0, 20.0, 10.0,
        style=arrow_mod.NOTCHED, head_size=5.0,
        stroke_width=3.0, double_headed=True, outline=True,
    )
    ar.stroke_color = colors.RED
    imp.set_roi(ar)
    recorder._record_4_ints("makeArrow", 2, 3, 20, 10)
    rec_text = buf.get_text()
    assert 'makeArrow(2, 3, 20, 10, "notched outline double small");' in rec_text
    assert "Roi.setStrokeWidth(3);" in rec_text
    assert 'Roi.setStrokeColor("red");' in rec_text
