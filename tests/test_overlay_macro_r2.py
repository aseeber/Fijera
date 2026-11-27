"""Tests for Ruling R2 `Overlay.*` macro built-ins (`Functions.java:6752-6937`)."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import analyzer, image_plus, macro, overlay_labels
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_builtins_image_io import OVERLAY_MEMBERS, OVERLAY_MEMBERS_ABSENT
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


def _run(code: str) -> None:
    Interpreter().run_with_argument(code, None)


@pytest.fixture(autouse=True)
def _clean_state():
    saved_show_listener = image_plus.show_listener
    image_plus.show_listener = None
    macro.batch_mode = False
    Interpreter.imageTable = None
    WindowManager.reset()
    analyzer.set_results_table(None)
    yield
    macro.batch_mode = False
    Interpreter.imageTable = None
    WindowManager.reset()
    analyzer.set_results_table(None)
    image_plus.show_listener = saved_show_listener


def _new_image(title: str = "t.tif", h: int = 32, w: int = 32, mode: str = "8-bit black") -> ImagePlus:
    _run(f'setBatchMode(true); newImage("{title}", "{mode}", {w}, {h}, 1);')
    imp = WindowManager.current_image
    assert imp is not None
    return imp


# -- 1. Inventories -----------------------------------------------------------------------


def test_overlay_r2_inventories_reflect_transcribed_and_absent_arms():
    newly_transcribed = {
        "selectable", "drawLabels", "useNamesAsLabels",
        "fill", "setLabelFontSize", "setLabelColor",
    }
    still_absent = {
        "lineTo", "moveTo", "drawLine", "drawRect", "drawEllipse", "drawString",
        "add", "cropAndSave", "xor",
    }
    assert newly_transcribed <= set(OVERLAY_MEMBERS)
    assert set(OVERLAY_MEMBERS_ABSENT) == still_absent
    assert not set(OVERLAY_MEMBERS) & set(OVERLAY_MEMBERS_ABSENT)


# -- 2. Overlay.selectable, drawLabels, useNamesAsLabels ----------------------------------


def test_overlay_selectable_draw_labels_and_use_names_as_labels():
    imp = _new_image()
    # Before any overlay exists, all three are silent no-ops (Functions.java:6780-6810)
    _run("Overlay.selectable(false); Overlay.drawLabels(true); Overlay.useNamesAsLabels(true);")
    assert imp.overlay is None

    draws = []
    imp.repaint_listener = draws.append
    _run("makeRectangle(2, 2, 8, 8);")
    imp.roi.name = "cell1"
    _run("Overlay.addSelection;")
    assert isinstance(imp.overlay, Overlay)
    assert imp.overlay.is_selectable() is True
    assert imp.overlay.get_draw_labels() is False
    assert imp.overlay.get_draw_names() is False

    draws.clear()
    _run("Overlay.selectable(false);")
    assert imp.overlay.is_selectable() is False
    _run("Overlay.selectable(true);")
    assert imp.overlay.is_selectable() is True

    _run("Overlay.drawLabels(true);")
    assert imp.overlay.get_draw_labels() is True
    assert len(draws) == 1

    _run("Overlay.useNamesAsLabels(true);")
    assert imp.overlay.get_draw_names() is True
    assert len(draws) == 2

    _run("Overlay.useNamesAsLabels(false); Overlay.drawLabels(false);")
    assert imp.overlay.get_draw_names() is False
    assert imp.overlay.get_draw_labels() is False
    assert len(draws) == 4


def test_overlay_boolean_flags_reject_non_boolean_args():
    _new_image()
    _run("makeRectangle(1, 1, 4, 4); Overlay.addSelection;")
    for call in (
        'Overlay.selectable("yes");',
        'Overlay.drawLabels("yes");',
        'Overlay.useNamesAsLabels("yes");',
    ):
        with pytest.raises(MacroError):
            _run(call)


# -- 3. Overlay.setLabelFontSize & Overlay.setLabelColor ----------------------------------


def test_overlay_set_label_font_size_with_and_without_options():
    imp = _new_image()
    _run("makeRectangle(2, 2, 10, 10); Overlay.addSelection;")

    _run("Overlay.setLabelFontSize(14);")
    assert imp.overlay.get_label_font() == ("SansSerif", "PLAIN", 14)
    assert imp.overlay.get_draw_labels() is True
    assert imp.overlay.scalable_labels() is False
    assert imp.overlay.get_draw_backgrounds() is False

    _run('Overlay.setLabelFontSize(18, "scale bold background");')
    assert imp.overlay.get_label_font() == ("SansSerif", "BOLD", 18)
    assert imp.overlay.scalable_labels() is True
    assert imp.overlay.get_draw_backgrounds() is True
    assert imp.overlay.get_draw_labels() is True

    _run('Overlay.setLabelFontSize(10, "plain");')
    assert imp.overlay.get_label_font() == ("SansSerif", "PLAIN", 10)
    assert imp.overlay.scalable_labels() is False
    assert imp.overlay.get_draw_backgrounds() is False


def test_overlay_set_label_color_one_and_two_args():
    imp = _new_image()
    _run("makeRectangle(2, 2, 10, 10); Overlay.addSelection;")

    _run('Overlay.setLabelColor("red");')
    assert imp.overlay.get_label_color() == (255, 0, 0)
    assert imp.overlay.get_draw_labels() is True
    assert imp.overlay.get_draw_backgrounds() is False

    _run('Overlay.setLabelColor("#123456", "black");')
    assert imp.overlay.get_label_color() == (0x12, 0x34, 0x56)
    assert imp.overlay.get_draw_labels() is True
    assert imp.overlay.get_draw_backgrounds() is True


def _add_window_image(title: str = "t.tif", h: int = 32, w: int = 32) -> ImagePlus:
    imp = ImagePlus.from_array(title, np.zeros((h, w), dtype=np.uint8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    return imp


def test_overlay_label_setters_error_paths():
    _add_window_image()
    with pytest.raises(MacroError) as caught:
        _run("Overlay.setLabelFontSize(12);")
    assert "No overlay" in caught.value.message
    with pytest.raises(MacroError) as caught:
        _run('Overlay.setLabelColor("red");')
    assert "No overlay" in caught.value.message

    _run("makeRectangle(1, 1, 4, 4); Overlay.addSelection;")
    with pytest.raises(MacroError):
        _run('Overlay.setLabelColor("notacolor");')
    with pytest.raises(MacroError):
        _run('Overlay.setLabelColor("red", "notacolor");')


# -- 4. Overlay.fill ----------------------------------------------------------------------


def test_overlay_fill_foreground_only_and_with_background():
    imp = _new_image(h=16, w=16, mode="8-bit black")
    # Seed a pixel outside the ROIs to check foreground-only vs fg+bg clearing
    imp.plane()[0, 0] = 42
    _run(
        "makeRectangle(2, 2, 4, 4); Overlay.addSelection;"
        "makeOval(8, 8, 6, 6); Overlay.addSelection;"
        'Overlay.fill("white");'
    )
    plane = imp.plane()
    assert int(plane[0, 0]) == 42
    assert int(plane[3, 3]) == 255
    assert int(plane[10, 10]) == 255

    # Two-arg form clears whole image to background first, then fills ROIs
    _run('Overlay.fill("white", "black");')
    plane2 = imp.plane()
    assert int(plane2[0, 0]) == 0
    assert int(plane2[3, 3]) == 255
    assert int(plane2[10, 10]) == 255


def test_overlay_fill_rgb_and_error_paths():
    imp = _new_image(h=12, w=12, mode="RGB black")
    assert imp.image_type == COLOR_RGB
    _run(
        "makeRectangle(2, 2, 4, 4); Overlay.addSelection;"
        'Overlay.fill("#ff0000", "#0000ff");'
    )
    px = imp.plane()
    assert int(px[0, 0]) == 0xFF0000FF
    assert int(px[3, 3]) == 0xFFFF0000


def test_overlay_fill_error_paths():
    _add_window_image()
    with pytest.raises(MacroError) as caught:
        _run('Overlay.fill("red");')
    assert "No overlay" in caught.value.message
    _run("makeRectangle(1, 1, 3, 3); Overlay.addSelection;")
    with pytest.raises(MacroError):
        _run('Overlay.fill("notacolor");')
    with pytest.raises(MacroError):
        _run('Overlay.fill("red", "notacolor");')


# -- 5. Overlay object identity, addSelection, copy/paste, and flatten --------------------


def test_overlay_add_selection_and_copy_paste_preserve_overlay_properties():
    saved = overlay_labels.default_overlay.duplicate()
    try:
        overlay_labels.default_overlay.draw_labels(True)
        overlay_labels.default_overlay.set_label_color((0, 255, 0))

        imp_a = _add_window_image("a.tif", 48, 48)
        _run("makeRectangle(4, 4, 16, 16);")
        imp_a.roi.name = "alpha"
        _run("Overlay.addSelection;")
        assert isinstance(imp_a.overlay, Overlay)
        assert imp_a.overlay.get_draw_labels() is True
        assert imp_a.overlay.get_label_color() == (0, 255, 0)

        imp_b = _add_window_image("b.tif", 48, 48)
        WindowManager.set_current_image(imp_a)
        _run(
            'Overlay.useNamesAsLabels(true);'
            'Overlay.setLabelFontSize(14, "scale bold back");'
            'Overlay.setLabelColor("red");'
            'Overlay.selectable(false);'
            'Overlay.copy;'
            'selectImage("b.tif");'
            'Overlay.paste;'
        )
        assert isinstance(imp_b.overlay, Overlay)
        assert imp_b.overlay is not imp_a.overlay
        assert imp_b.overlay[0] is not imp_a.overlay[0]
        assert imp_b.overlay.get_draw_labels() is True
        assert imp_b.overlay.get_draw_names() is True
        assert imp_b.overlay.get_draw_backgrounds() is True
        assert imp_b.overlay.get_label_color() == (255, 0, 0)
        assert imp_b.overlay.get_label_font() == ("SansSerif", "BOLD", 14)
        assert imp_b.overlay.scalable_labels() is True
        assert imp_b.overlay.is_selectable() is False

        flat = imp_b.flatten()
        assert flat.image_type == COLOR_RGB
        # Red label ink rendered inside the ROI interior
        interior = flat.plane()[6:18, 6:18]
        assert int(((interior >> 16) & 0xFF).max()) > 128
    finally:
        overlay_labels.default_overlay = saved


def test_overlay_paste_empty_clipboard_errors():
    _new_image()
    with pytest.raises(MacroError) as caught:
        _run("Overlay.paste;")
    assert "Overlay clipboard empty" in caught.value.message


# -- 6. Absent arms remain honest NotTranscribed ------------------------------------------


def test_overlay_absent_arms_remain_not_transcribed():
    _add_window_image()
    _run("makeRectangle(1, 1, 4, 4); Overlay.addSelection;")
    for call in (
        "Overlay.lineTo(1, 2);",
        "Overlay.moveTo(1, 2);",
        "Overlay.drawLine(0, 0, 5, 5);",
        "Overlay.drawRect(1, 1, 4, 4);",
        "Overlay.drawEllipse(1, 1, 4, 4);",
        'Overlay.drawString("hi", 2, 8);',
        "Overlay.add;",
        'Overlay.cropAndSave("/tmp/", "tif");',
        "idx = newArray(0); Overlay.xor(idx);",
    ):
        with pytest.raises(NotTranscribed):
            _run(call)

    _add_window_image("empty.tif")
    with pytest.raises(MacroError) as caught:
        _run("idx = newArray(0); Overlay.xor(idx);")
    assert "No overlay" in caught.value.message
