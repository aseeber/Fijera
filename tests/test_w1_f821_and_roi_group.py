"""Brief W1-1: the five Layer-A `F821` undefined names, and `Roi.getGroupColor`.

Four of the five were live `NameError`s on arms that run — `os` in
`drag_and_drop.open_directory`, `plugin_filter.DONE` in `ImageMath.show_dialog`, `IJ` in
`String.copyResults`, and `float_roi` in `Roi.get_inverse` — and the fifth was a forward
annotation (`histogram_window.get_results_table -> "ResultsTable"`) with no
`TYPE_CHECKING` import behind it. Each test below drives the arm the name was on.
"""
from __future__ import annotations

import typing

import numpy as np
import pytest

from pyfiji.ij1 import (
    analyzer,
    clipboard,
    drag_and_drop,
    generic_dialog,
    histogram_window,
    image_math,
    lut,
    roi as roi_module,
    text_panel,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.plugin_filter import DONE
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _reset_session():
    saved_roi_color = roi_module.ROI_COLOR
    saved_default_group = roi_module.default_group
    saved_group_color = roi_module.group_color
    saved_lut = roi_module._glasbey_lut
    saved_panel = IJ._text_panel
    IJ.logs.clear()
    IJ.log_listener = None
    IJ.status_listener = None
    clipboard.system_clipboard = None
    yield
    roi_module.ROI_COLOR = saved_roi_color
    roi_module.default_group = saved_default_group
    roi_module.group_color = saved_group_color
    roi_module._glasbey_lut = saved_lut
    IJ._text_panel = saved_panel
    IJ.logs.clear()
    IJ.log_listener = None
    IJ.status_listener = None
    clipboard.system_clipboard = None
    WindowManager.close_all_windows()


# -- 1. drag_and_drop.open_directory, DragAndDrop.java:209-219 ----------------
def test_open_directory_lists_a_real_directory_and_survives_a_missing_one(
        tmp_path, monkeypatch):
    """`os.listdir` at the top of `openDirectory` — the name that was not imported."""
    from pyfiji.ij1 import folder_opener
    from pyfiji.ij1.file_saver import FileSaver

    plane = np.zeros((4, 4), dtype=np.uint8)
    for name in ("a.tif", "b.tif"):
        imp = ImagePlus.from_array(name, plane.copy(), image_type=GRAY8)
        assert FileSaver(imp).save_as_tiff(str(tmp_path / name))

    # `FolderOpener.run` is the dialog-bearing half of `:218`; what this test is about
    # is the three statements above it, `os.listdir` included.
    ran: list[str] = []

    def _record_run(self, arg):
        ran.append(self.directory)
        WindowManager.set_temp_current_image(
            ImagePlus.from_array("stack", plane.copy(), image_type=GRAY8))

    monkeypatch.setattr(folder_opener.FolderOpener, "run", _record_run)

    dd = drag_and_drop.DragAndDrop()
    opened = dd.open_directory(tmp_path, str(tmp_path))
    assert opened is not None
    assert len(ran) == 1 and ran[0].endswith(("/", "\\"))

    missing = tmp_path / "no-such-folder"
    assert dd.open_directory(missing, str(missing)) is None
    assert dd.open_directory(tmp_path, None) is None


# -- 2. ImageMath.showDialog, ImageMath.java:463-464 --------------------------
def test_canceling_image_math_s_dialog_returns_done(monkeypatch):
    """`:464` is `return DONE`, and `DONE` is `plugin_filter`'s 4096."""
    def _cancel(self):
        self.was_canceled = True

    monkeypatch.setattr(generic_dialog.GenericDialog, "show_dialog", _cancel)
    imp = ImagePlus.from_array("m", np.zeros((8, 8), dtype=np.uint8), image_type=GRAY8)
    plugin = image_math.ImageMath()
    plugin.setup("add", imp)
    assert plugin.show_dialog(imp, "Add...", None) == DONE


# -- 3. String.copyResults, Functions.java:5077-5085 --------------------------
def test_string_copy_results_errors_with_no_results_window():
    IJ._text_panel = None
    analyzer.get_results_table().reset()
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument("String.copyResults();", None)
    assert caught.value.message == "No results"


def test_string_copy_results_copies_the_rows_to_the_clipboard():
    tp = text_panel.TextPanel("Results")
    tp.set_column_headings("A\tB")
    tp.append_line("1\t2")
    tp.append_line("3\t4")
    IJ._text_panel = tp

    tp.set_selection(1, 1)
    Interpreter().run_with_argument("String.copyResults();", None)
    assert clipboard.paste_text() == "3\t4"

    tp.reset_selection()
    Interpreter().run_with_argument("String.copyResults();", None)
    pasted = clipboard.paste_text()
    assert "1\t2" in pasted and "3\t4" in pasted


# -- 4. histogram_window.get_results_table's annotation -----------------------
def test_get_results_table_s_forward_annotation_resolves():
    from pyfiji.ij1.results_table import ResultsTable

    # The import stays behind `TYPE_CHECKING`, so the runtime graph is untouched …
    assert histogram_window.TYPE_CHECKING is False
    assert not hasattr(histogram_window, "ResultsTable")
    # … and the annotation a checker sees now names a class that exists.
    hints = typing.get_type_hints(histogram_window.HistogramWindow.get_results_table,
                                  localns={"ResultsTable": ResultsTable})
    assert hints["return"] is ResultsTable


# -- 5. Roi.getInverse' four subpixel edges, Roi.java:183-188 ----------------
def _inverse_bounds(x, y, w, h, imp):
    inv = roi_module.of_doubles(x, y, w, h).get_inverse(imp)
    assert inv.type == roi_module.RECTANGLE
    assert inv.sub_pixel is True
    return inv.float_bounds()


def test_inverting_an_edge_aligned_subpixel_rectangle_on_all_four_edges():
    imp = ImagePlus.from_array("inv", np.zeros((10, 10), dtype=np.uint8),
                               image_type=GRAY8)
    # top edge: 0,0,10,5.5 -> the strip below it
    assert _inverse_bounds(0.0, 0.0, 10.0, 5.5, imp) == (0.0, 5.5, 10.0, 4.5)
    # bottom edge: 0,4.5,10,5.5 -> the strip above it
    assert _inverse_bounds(0.0, 4.5, 10.0, 5.5, imp) == (0.0, 0.0, 10.0, 4.5)
    # left edge: 0,0,4.5,10 -> the strip right of it
    assert _inverse_bounds(0.0, 0.0, 4.5, 10.0, imp) == (4.5, 0.0, 5.5, 10.0)
    # right edge: 5.5,0,4.5,10 -> the strip left of it
    assert _inverse_bounds(5.5, 0.0, 4.5, 10.0, imp) == (0.0, 0.0, 5.5, 10.0)


# -- 6. Roi.getGroupColor / Roi.setGroup, Roi.java:1887-1918 ------------------
def test_group_zero_is_the_roi_colour_and_reads_no_lut():
    roi_module._glasbey_lut = None
    assert roi_module.get_group_color(0) == roi_module.ROI_COLOR
    assert roi_module._glasbey_lut is None
    assert IJ.logs == []


def test_a_group_above_zero_takes_entry_group_of_the_cached_palette():
    palette = np.zeros((256, 3), dtype=np.uint8)
    palette[3] = (12, 34, 56)
    roi_module._glasbey_lut = lut.Lut(palette)
    assert roi_module.get_group_color(3) == (12, 34, 56)
    assert IJ.logs == []


def test_a_missing_glasbey_lut_logs_once_and_falls_back_to_the_roi_colour(monkeypatch):
    from pyfiji.ij1 import lut_loader

    tried = []

    def _no_lut(path_or_url):
        tried.append(path_or_url)
        return None

    monkeypatch.setattr(lut_loader, "open_lut", _no_lut)
    roi_module._glasbey_lut = None
    assert roi_module.get_group_color(5) == roi_module.ROI_COLOR
    assert [p.startswith("noerror:") for p in tried] == [True, True]
    assert tried[0].endswith("Glasbey.lut") and tried[1].endswith("glasbey.lut")
    assert len(IJ.logs) == 1
    assert IJ.logs[0].startswith("LUT not found: ")
    assert IJ.logs[0].endswith("glasbey.lut")


def test_set_group_sets_the_stroke_colour_and_clears_it_on_the_way_back():
    palette = np.zeros((256, 3), dtype=np.uint8)
    palette[7] = (200, 100, 50)
    roi_module._glasbey_lut = lut.Lut(palette)

    r = Roi(1, 1, 5, 5)
    assert r.group == 0
    r.set_group(7)                                            # Roi.java:1891-1892
    assert r.group == 7
    assert r.stroke_color == (200, 100, 50)

    r.set_group(0)                                            # Roi.java:1893-1894
    assert r.group == 0
    assert r.stroke_color is None

    # group 0 on a ROI already in group 0 leaves a hand-set colour alone (`:1893`)
    r.stroke_color = (1, 2, 3)
    r.set_group(0)
    assert r.stroke_color == (1, 2, 3)


def test_set_group_rejects_a_group_outside_zero_to_255():
    r = Roi(0, 0, 4, 4)
    with pytest.raises(ValueError) as caught:
        r.set_group(-1)                                       # Roi.java:1889-1890
    assert str(caught.value) == "Invalid group: -1"
    with pytest.raises(ValueError):
        r.set_group(256)
