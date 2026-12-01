"""Unit and macro tests for B28-3: 8 Overlay.* built-ins and RoiManager Properties... dialog."""
from __future__ import annotations

import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ij1 import (
    colors,
    generic_dialog,
    image_plus,
    image_roi,
    interpreter,
    macro,
    opener,
    recorder,
    roi as roi_module,
    roi_decoder,
    roi_manager,
    shape_roi,
    text_roi,
)
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.macro_builtins_image_io import OVERLAY_MEMBERS, OVERLAY_MEMBERS_ABSENT
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.roi import OVAL, RECTANGLE, Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


def _run(code: str) -> None:
    Interpreter().run_with_argument(code, None)


class _DummyWin:
    def get_canvas(self):
        return None


class _FakeRecorderInstance:
    def selected_mode(self):
        return "Python"


class _FakeRecorderTextArea:
    def __init__(self):
        self.lines: list[str] = []

    def append(self, text: str) -> None:
        self.lines.append(text)

    def get_text(self) -> str:
        return "".join(self.lines)


@pytest.fixture(autouse=True)
def _clean_env():
    saved_show_listener = image_plus.show_listener
    saved_gd_listener = generic_dialog.show_listener
    saved_gd_measurer = generic_dialog.measurer
    saved_roi_color = roi_module.get_color()

    image_plus.show_listener = None
    generic_dialog.show_listener = None
    generic_dialog.measurer = None
    macro.batch_mode = False
    macro.set_options(None)
    Interpreter.imageTable = None
    WindowManager.reset()
    roi_manager.reset_statics()
    text_roi.reset_statics()
    recorder.reset_statics()
    yield
    macro.batch_mode = False
    macro.set_options(None)
    Interpreter.imageTable = None
    WindowManager.reset()
    roi_manager.reset_statics()
    text_roi.reset_statics()
    recorder.reset_statics()
    roi_module.set_color(saved_roi_color)
    image_plus.show_listener = saved_show_listener
    generic_dialog.show_listener = saved_gd_listener
    generic_dialog.measurer = saved_gd_measurer


def _make_imp(name="test.tif", w=64, h=64, slices=1, pixels=None):
    if pixels is None:
        pixels = np.zeros((1, slices, 1, h, w), dtype=np.uint8)
    imp = ImagePlus.from_array(name, pixels)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    return imp


def test_inventories_and_pyside6_isolation():
    """OVERLAY_MEMBERS (43), OVERLAY_MEMBERS_ABSENT ('xor' only), BUTTON_REFUSALS ({}), and no PySide6."""
    assert len(OVERLAY_MEMBERS) == 43
    assert set(OVERLAY_MEMBERS_ABSENT) == {"xor"}
    assert not set(OVERLAY_MEMBERS) & set(OVERLAY_MEMBERS_ABSENT)
    assert roi_manager.BUTTON_REFUSALS == {}

    script = (
        "import sys, numpy as np\n"
        "from pyfiji.ij1 import generic_dialog, interpreter, macro, roi_manager\n"
        "from pyfiji.ij1.image_plus import ImagePlus\n"
        "from pyfiji.ij1.roi import Roi\n"
        "from pyfiji.ij1.window_manager import WindowManager\n"
        "imp = ImagePlus.from_array('t.tif', np.zeros((1, 1, 1, 64, 64), dtype=np.uint8))\n"
        "WindowManager.add_image(imp)\n"
        "WindowManager.set_current_image(imp)\n"
        "interpreter.Interpreter().run(\n"
        "    'setBatchMode(true); setColor(\"red\"); setLineWidth(2); '\n"
        "    'Overlay.moveTo(2, 3); Overlay.lineTo(10, 12); Overlay.drawRect(20, 20, 8, 8); '\n"
        "    'Overlay.drawEllipse(30, 30, 10, 10); Overlay.drawString(\"hi\", 5, 25); '\n"
        "    'Overlay.show();'\n"
        ")\n"
        "rm = roi_manager.RoiManager()\n"
        "rm.add_roi(Roi(1, 1, 10, 10))\n"
        "generic_dialog.measurer = lambda: (lambda text, font=None: len(text) * 7)\n"
        "generic_dialog.show_listener = lambda gd: setattr(gd, 'was_canceled', False)\n"
        "macro.set_options('name=box stroke=blue width=3 fill=yellow')\n"
        "rm.action_performed('Properties...')\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    res = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr + res.stdout


# ---------------------------------------------------------------------------
# Overlay.* macro built-ins (moveTo, lineTo, drawLine, drawRect, drawEllipse,
# drawString, add, cropAndSave)
# ---------------------------------------------------------------------------


def test_overlay_path_drawing_move_line_drawline_add_show():
    """moveTo, lineTo, drawLine accumulate GeneralPath and commit via add/show."""
    imp = _make_imp()
    interp = Interpreter()
    # In ImageJ, offscreenOverlay/overlayPath live on Functions for one macro run
    # (or across statements using the same Functions instance).
    interp.run_with_argument(
        'setBatchMode(true); '
        'setColor("red"); setLineWidth(3); '
        'Overlay.lineTo(10, 20); '       # implicit moveTo(0, 0) when overlayPath is null
        'Overlay.moveTo(5, 6); '
        'Overlay.drawLine(1, 2, 15, 16); '
        'Overlay.add();',
        None,
    )
    # Not yet committed to imp.overlay until Overlay.show()
    assert imp.overlay is None

    interp2 = Interpreter()
    interp2.run_with_argument(
        'setBatchMode(true); '
        'setColor("red"); setLineWidth(3); '
        'Overlay.lineTo(10, 20); '
        'Overlay.moveTo(5, 6); '
        'Overlay.drawLine(1, 2, 15, 16); '
        'Overlay.add(); '
        'Overlay.show();',
        None,
    )
    assert isinstance(imp.overlay, Overlay)
    assert len(imp.overlay) == 1
    r = imp.overlay[0]
    assert r.type == roi_module.COMPOSITE
    assert r.stroke_color == (255, 0, 0)
    assert r.stroke_width == 3.0
    assert r.bounds_rect() == (0, 0, 15, 20)
    segs = shape_roi.get_shape(r).segments
    assert segs == [
        ("M", 0.0, 0.0),
        ("L", 10.0, 20.0),
        ("M", 5.0, 6.0),
        ("M", 1.0, 2.0),
        ("L", 15.0, 16.0),
    ]


def test_overlay_add_is_noop_without_path_and_setposition_flushes_path():
    """Overlay.add() with no pending path does nothing; setPosition flushes pending path."""
    imp = _make_imp(slices=3)
    _run("setBatchMode(true); Overlay.add();")
    assert imp.overlay is None

    _run("Overlay.moveTo(2, 2); Overlay.lineTo(12, 12); Overlay.setPosition(2); Overlay.show();")
    assert imp.overlay is not None
    assert len(imp.overlay) == 1
    assert imp.overlay[0].position == 2


def test_overlay_draw_rect_and_draw_ellipse():
    """drawRect and drawEllipse round coords, flush pending path, and build ShapeRoi."""
    imp = _make_imp()
    _run(
        'setBatchMode(true); '
        'setColor("cyan"); setLineWidth(2); '
        'Overlay.moveTo(1, 1); Overlay.lineTo(4, 4); '
        'Overlay.drawRect(9.6, 19.4, 10.2, 8.7); '
        'Overlay.drawEllipse(30, 10, 12, 16); '
        'Overlay.show();'
    )
    assert len(imp.overlay) == 3

    path_roi, rect_roi, ell_roi = imp.overlay[0], imp.overlay[1], imp.overlay[2]
    assert path_roi.bounds_rect() == (1, 1, 3, 3)

    assert rect_roi.type == roi_module.COMPOSITE
    assert rect_roi.bounds_rect() == (10, 19, 10, 9)
    assert rect_roi.stroke_color == (0, 255, 255)
    assert rect_roi.stroke_width == 2.0
    assert shape_roi.get_shape(rect_roi).segments == [
        ("M", 0.0, 0.0),
        ("L", 10.0, 0.0),
        ("L", 10.0, 9.0),
        ("L", 0.0, 9.0),
        ("Z",),
    ]

    assert ell_roi.type == roi_module.COMPOSITE
    assert ell_roi.bounds_rect() == (30, 10, 12, 16)
    ell_segs = shape_roi.get_shape(ell_roi).segments
    assert ell_segs[0][0] == "M"
    assert [s[0] for s in ell_segs] == ["M", "C", "C", "C", "C", "Z"]


def test_overlay_draw_string_default_and_styled():
    """Overlay.drawString creates SUBTYPE_TEXT Roi using box_from_baseline, font, angle, justification."""
    imp = _make_imp()
    _run('setBatchMode(true); setColor("yellow"); Overlay.drawString("Hello", 10, 30); Overlay.show();')
    assert len(imp.overlay) == 1
    r0 = imp.overlay[0]
    assert r0.type == RECTANGLE
    assert r0.subtype == roi_decoder.SUBTYPE_TEXT
    assert r0.text == "Hello"
    assert r0.text_font == ("SansSerif", "PLAIN", 12)
    assert r0.anti_alias is True
    assert r0.angle == 0.0
    assert r0.justification == text_roi.LEFT
    assert r0.stroke_color == (255, 255, 0)
    expected_box = text_roi.box_from_baseline(10, 30, "Hello", 12, style="PLAIN", family="SansSerif")
    assert r0.bounds_rect() == expected_box

    # Styled + angle + center justification
    _run(
        'setFont("SansSerif", 14, "bold no-anti"); '
        'setJustification("center"); '
        'Overlay.drawString("Hi", 25, 45, 15.0); '
        'Overlay.show();'
    )
    assert len(imp.overlay) == 2
    r1 = imp.overlay[1]
    assert r1.text_font == ("SansSerif", "BOLD", 14)
    assert r1.justification == text_roi.CENTER
    assert r1.angle == 15.0
    assert r1.anti_alias is True  # angle != 0 forces antialiasing on
    expected_box1 = text_roi.box_from_baseline(
        25, 45, "Hi", 14, style="BOLD", family="SansSerif", justification=text_roi.CENTER,
    )
    assert r1.bounds_rect() == expected_box1

    # non-antialiased without angle stays False
    _run('setFont("SansSerif", 14, "non-anti"); Overlay.drawString("Plain", 5, 20);')
    assert imp.overlay[2].anti_alias is False

    # non-scalable text refuses honestly
    with pytest.raises(NotTranscribed, match="non_scalable|setNonScalable"):
        _run('setFont("SansSerif", 12, "nonscal"); Overlay.drawString("NS", 5, 20);')


def test_overlay_crop_and_save_tif_png_jpg_and_show(tmp_path):
    """Overlay.cropAndSave crops overlay ROIs to tif/png/jpg files or shows a stack."""
    vol = np.zeros((1, 2, 1, 40, 40), dtype=np.uint8)
    vol[0, 0, 0, 5:15, 10:22] = 77
    vol[0, 1, 0, 20:28, 4:14] = 155
    imp = _make_imp("sample.tif", w=40, h=40, slices=2, pixels=vol)

    ov = Overlay()
    r1 = Roi(10, 5, 12, 10, type=RECTANGLE, position=1, name="box1")
    r2 = Roi(4, 20, 10, 8, type=OVAL, position=2)
    ov.add(r1)
    ov.add(r2)
    imp.set_overlay(ov)

    tif_dir = tmp_path / "tifs"
    tif_dir.mkdir()
    dir_arg = str(tif_dir).replace("\\", "/") + "/"
    _run(f'Overlay.cropAndSave("{dir_arg}", "tif");')

    f1 = tif_dir / "0010-0005.tif"
    f2 = tif_dir / "0004-0020.tif"
    assert f1.is_file()
    assert f2.is_file()
    re1 = opener.open_image(str(f1))
    re2 = opener.open_image(str(f2))
    assert (re1.width, re1.height) == (12, 10)
    assert np.all(re1.plane() == 77)
    assert (re2.width, re2.height) == (10, 8)
    assert np.all(re2.plane() == 155)
    # Non-rectangular ROI gets cloned & relocated to (0, 0) on the cropped image
    assert re2.roi is not None
    assert re2.roi.type == OVAL
    assert re2.roi.bounds_rect() == (0, 0, 10, 8)

    # PNG output
    png_dir = tmp_path / "pngs"
    png_dir.mkdir()
    png_arg = str(png_dir).replace("\\", "/") + "/"
    _run(f'Overlay.cropAndSave("{png_arg}", "png");')
    assert (png_dir / "0010-0005.png").is_file()
    assert (png_dir / "0004-0020.png").is_file()

    # JPG output
    jpg_dir = tmp_path / "jpgs"
    jpg_dir.mkdir()
    jpg_arg = str(jpg_dir).replace("\\", "/") + "/"
    _run(f'Overlay.cropAndSave("{jpg_arg}", "jpg");')
    assert (jpg_dir / "0010-0005.jpg").is_file()
    assert (jpg_dir / "0004-0020.jpg").is_file()

    # "show" creates CROPPED_ stack and shows without writing files
    interp = Interpreter()
    interp.run_with_argument(
        'setBatchMode(true); Overlay.cropAndSave("", "show"); '
        'List.set("title", getTitle()); '
        'List.set("w", getWidth()); List.set("h", getHeight()); '
        'List.set("slices", nSlices);',
        None,
    )
    assert interp.func.props["title"] == "CROPPED_sample.tif"
    assert interp.func.props["slices"] == "2"
    assert (interp.func.props["w"], interp.func.props["h"]) == ("12", "10")



# ---------------------------------------------------------------------------
# RoiManager Properties... dialog (RoiManager.setProperties, :1509-1643)
# ---------------------------------------------------------------------------


def _install_gd_harness(field_updates=None, cancel=False):
    """Install headless measurer and show_listener for RoiProperties GenericDialog."""
    shown = []
    generic_dialog.measurer = lambda: (lambda text, font=None: len(text) * 7)

    def _listener(gd):
        shown.append(gd)
        if cancel:
            gd.was_canceled = True
            return
        gd.was_canceled = False
        if field_updates:
            field_updates(gd)

    generic_dialog.show_listener = _listener
    return shown


def test_rm_properties_empty_manager_is_noop():
    """n == 0 returns immediately without constructing RoiProperties dialog."""
    shown = _install_gd_harness()
    rm = roi_manager.RoiManager()
    assert rm.set_properties() is None
    rm.action_performed("Properties...")
    assert shown == []


def test_rm_properties_macro_options_single_and_multi_roi():
    """RoiManager.set_properties drives RoiProperties via GenericDialog macro options."""
    imp = _make_imp(slices=5)
    draws = []
    imp.repaint_listener = draws.append

    rm = roi_manager.RoiManager()
    r0 = Roi(2, 3, 10, 12, name="cell0")
    r1 = Roi(15, 16, 8, 8, name="cell1")
    rm.add_roi(r0)
    rm.add_roi(r1)
    imp.set_roi(r0)
    rm.set_selected_indexes([0])

    # Macro-options path on single ROI (note: RoiProperties resets initial fillc to 'none' in macro mode)
    _install_gd_harness()
    macro.batch_mode = True
    macro.set_options("name=renamed_cell position=4 group=2 stroke=red width=3 fill=blue")
    rm.action_performed("Properties...")

    got0 = rm.get_roi(0)
    assert got0.name == "renamed_cell"
    assert rm.get_name(0) == "renamed_cell"
    assert got0.position == 4
    assert got0.group == 2
    # On area ROIs, setting a non-null fill_color clears stroke_color (Roi.setFillColor)
    assert got0.fill_color == colors.BLUE
    assert got0.stroke_color is None
    assert got0.stroke_width == 3.0
    assert rm.default_line_width == 3
    assert rm.default_color == colors.RED
    assert imp.roi.fill_color == colors.BLUE
    assert imp.roi.stroke_width == 3.0
    assert imp.roi.group == 2
    assert len(draws) >= 1

    # Multi-ROI selection uses "range: 1-2" and updates both without renaming individuals
    rm.set_selected_indexes([0, 1])
    macro.set_options("position=3 group=5 stroke=#112233 width=4 fill=none")
    rm.set_properties()
    for idx in (0, 1):
        g = rm.get_roi(idx)
        assert g.position == 3
        assert g.group == 5
        assert g.stroke_color == (0x11, 0x22, 0x33)
        assert g.stroke_width == 4.0
        assert g.fill_color is None
    assert rm.get_roi(0).name == "renamed_cell"
    assert rm.get_roi(1).name == "cell1"


def test_rm_properties_direct_dialog_ok_cancel_and_recording():
    """Direct GenericDialog interaction updates ROIs, records via Recorder, and respects Cancel."""
    imp = _make_imp(slices=4)
    rm = roi_manager.RoiManager()
    rm.add_roi(Roi(4, 5, 10, 10, name="roi_a"))
    rm.set_selected_indexes([0])

    # Set up active Recorder
    ta = _FakeRecorderTextArea()
    recorder.instance = _FakeRecorderInstance()
    recorder.text_area = ta
    recorder.recording = True

    def _edit_fields(gd):
        # Fields for "Properties ": 0=Name, 1=Position, 2=Group, 3=Stroke color, 4=Fill color; num 0=Width
        assert gd.title == "Properties "
        assert len(gd.checkbox) == 1  # "List coordinates (0)" because of trailing space
        gd.string_field[0].text = "roi_b"
        gd.string_field[1].text = "2"
        gd.string_field[2].text = "0"
        gd.string_field[3].text = "green"
        gd.string_field[4].text = "none"
        gd.number_field[0].text = "5"

    shown = _install_gd_harness(_edit_fields)
    rm.action_performed("Properties...")
    assert len(shown) == 1
    got = rm.get_roi(0)
    assert got.name == "roi_b"
    assert rm.get_name(0) == "roi_b"
    assert got.position == 2
    assert got.group == 0
    assert got.stroke_color == colors.GREEN
    assert got.stroke_width == 5.0
    assert got.fill_color is None

    rec = ta.get_text()
    assert "RoiManager.setGroup(0);" in rec
    assert "RoiManager.setPosition(2);" in rec
    assert 'roiManager("Set Color", "green");' in rec
    assert 'roiManager("Set Line Width", 5);' in rec

    # Script mode + fill color recording
    ta.lines.clear()
    recorder.script_output = True

    def _edit_fill(gd):
        gd.string_field[2].text = "3"
        gd.string_field[4].text = "cyan"

    _install_gd_harness(_edit_fill)
    rm.action_performed("Properties...")
    rec_script = ta.get_text()
    assert "rm.setGroup(3);" in rec_script
    assert "rm.setPosition(2);" in rec_script
    assert "Set Fill Color" in rec_script

    # Direct rm.set_properties() does NOT record (allow_recording is False outside action_performed)
    ta.lines.clear()
    recorder.script_output = False

    def _edit_red_clear_fill(gd):
        gd.string_field[3].text = "red"
        gd.string_field[4].text = "none"

    _install_gd_harness(_edit_red_clear_fill)
    rm.set_properties()
    assert ta.get_text() == ""
    assert rm.get_roi(0).stroke_color == colors.RED
    assert rm.get_roi(0).fill_color is None

    # Canceled dialog leaves properties unchanged
    _install_gd_harness(cancel=True)
    rm.action_performed("Properties...")
    assert rm.get_roi(0).stroke_color == colors.RED
    assert rm.get_roi(0).group == 3


def test_rm_properties_hyperstack_text_and_image_roi_and_confirm_all():
    """Hyperstack c,z,t position, TextRoi fields, ImageRoi opacity, and multi-ROI confirm."""
    # Hyperstack (2, 3, 2)
    hs = ImagePlus.from_array("hs.tif", np.zeros((2, 3, 2, 32, 32), dtype=np.uint8))
    WindowManager.add_image(hs)
    WindowManager.set_current_image(hs)
    hs.win = _DummyWin()

    rm = roi_manager.RoiManager()
    tr = Roi(
        2, 2, 20, 15, type=RECTANGLE, subtype=roi_decoder.SUBTYPE_TEXT,
        text="old", text_font=("SansSerif", "PLAIN", 12), name="t1",
    )
    r2 = Roi(10, 10, 8, 8, name="r2")
    rm.add_roi(tr)
    rm.add_roi(r2)

    # Single-ROI TextRoi edit
    rm.set_selected_indexes([0])

    def _edit_text(gd):
        # String fields: Name, Position(c,z,t), Group, Stroke color, Fill color
        gd.string_field[1].text = "2,3,1"
        gd.string_field[3].text = "blue"
        gd.number_field[0].text = "18"  # Font size
        gd.number_field[1].text = "10"  # Angle
        gd.choice[0].selected = 1       # "Center"
        gd.text_area1.text = "new text"

    _install_gd_harness(_edit_text)
    rm.set_properties()
    got_tr = rm.get_roi(0)
    assert got_tr.hyperstack_position is True
    assert (got_tr.channel, got_tr.slice, got_tr.frame) == (2, 3, 1)
    assert got_tr.text_font == ("SansSerif", "PLAIN", 18)
    assert got_tr.justification == text_roi.CENTER
    assert got_tr.text == "new text"
    assert got_tr.angle == 10.0

    # Confirmation dialog when all ROIs selected, n > 1, !is_macro, and imp.win is present:
    # single-label GenericDialog reaches GridBagLayout column-growth pass (NotTranscribed).
    rm.deselect()  # get_indexes() returns [0, 1] == get_count()
    seen_titles = []

    def _on_dialog(gd):
        seen_titles.append(gd.title)
        gd.was_canceled = False
        if gd.title == "Properties ":
            gd.string_field[3].text = "magenta"

    generic_dialog.measurer = lambda: (lambda text, font=None: len(text) * 7)
    generic_dialog.show_listener = _on_dialog
    with pytest.raises(NotTranscribed, match="column-growth"):
        rm.set_properties()
    assert seen_titles == ["Properties "]
    assert rm.get_roi(1).stroke_color != colors.MAGENTA

    # ImageRoi opacity via Image ROI Properties dialog
    rm2 = roi_manager.RoiManager()
    sub_imp = ImagePlus.from_array("sub.tif", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8))
    ir = image_roi.new(0, 0, sub_imp.processor())
    image_roi.set_opacity(ir, 0.5)
    ir.name = "img1"
    rm2.add_roi(ir)
    rm2.set_selected_indexes([0])

    def _edit_img_roi(gd):
        assert gd.title == "Image ROI Properties"
        gd.string_field[0].text = "img2"
        gd.number_field[0].text = "75"

    _install_gd_harness(_edit_img_roi)
    rm2.set_properties()
    assert rm2.get_roi(0).name == "img2"
    assert image_roi.get_opacity(rm2.get_roi(0)) == pytest.approx(0.75)
