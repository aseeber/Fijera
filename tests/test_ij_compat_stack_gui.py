"""Tests for the W3-2 additions to ``ij``, ``ij._wrap`` and ``ij.gui``.

Stacks (``ImageStack``, ``VirtualStack``), composites, ``ImagePlus.getProcessor`` and the
rest of ``ij.gui``: ``ShapeRoi``, ``TextRoi``, ``Arrow``, ``Wand``, ``Plot``,
``ProfilePlot``, ``NonBlockingGenericDialog`` and ``WaitForUserDialog``.
"""
from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

import ij
from ij import _wrap, gui as ij_gui


def _gray_stack(depth: int = 4, height: int = 5, width: int = 6) -> ij.ImagePlus:
    data = np.arange(depth * height * width, dtype=np.uint8).reshape(depth, height, width)
    return ij.ImagePlus("t", data)


# ------------------------------------------------------------------ module hygiene


def test_module_docstrings_keep_the_not_a_transcription_prefix():
    for mod in (ij, _wrap, ij_gui):
        assert mod.__doc__.startswith("NOT A TRANSCRIPTION")


def test_importing_ij_and_ij_gui_does_not_import_pyside6():
    code = "import sys; import ij, ij.gui; print('PySide6' in sys.modules)"
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip() == "False"


# ------------------------------------------------------------------ ImageStack


def test_image_stack_from_an_imageplus_reports_size_width_and_height():
    stack = _gray_stack().getStack()
    assert isinstance(stack, ij.ImageStack)
    assert (stack.getSize(), stack.size()) == (4, 4)
    assert (stack.getWidth(), stack.getHeight()) == (6, 5)


def test_empty_image_stack_grows_by_add_slice_and_keeps_labels():
    stack = ij.ImageStack(6, 5)
    assert stack.getSliceLabels() is None
    stack.addSlice("first", np.ones((5, 6), dtype=np.uint8))
    stack.addSlice("second", np.full((5, 6), 2, dtype=np.uint8))
    assert stack.getSize() == 2
    assert stack.getSliceLabels() == ["first", "second"]
    assert stack.getSliceLabel(2) == "second"
    stack.setSliceLabel("renamed", 1)
    assert stack.getSliceLabel(1) == "renamed"
    assert int(stack.getPixels(2)[0, 0]) == 2


def test_image_stack_with_a_size_allocates_that_many_blank_slices():
    assert ij.ImageStack(6, 5, 3).getSize() == 3
    assert ij.ImageStack(6, 5, 0).getSize() == 0


def test_delete_slice_and_delete_last_slice_shorten_the_stack():
    stack = _gray_stack().getStack()
    stack.deleteSlice(1)
    assert stack.getSize() == 3
    stack.deleteLastSlice()
    assert stack.getSize() == 2


def test_image_stack_crop_takes_a_sub_volume_and_duplicate_is_independent():
    stack = _gray_stack().getStack()
    cropped = stack.crop(1, 1, 0, 2, 3, 2)
    assert (cropped.getWidth(), cropped.getHeight(), cropped.getSize()) == (2, 3, 2)
    assert int(cropped.getPixels(1)[0, 0]) == int(stack.getPixels(1)[1, 1])
    copy = stack.duplicate()
    copy.getPixels(1)[0, 0] = 99
    assert int(stack.getPixels(1)[0, 0]) == 0


def test_image_stack_type_predicates_are_false_for_an_8_bit_stack():
    stack = _gray_stack().getStack()
    assert stack.isRGB() is False
    assert stack.isHSB() is False
    assert stack.isVirtual() is False
    assert stack.getProcessor(1) is not None


def test_virtual_stack_is_an_image_stack_and_reports_itself_virtual():
    vstack = ij.VirtualStack(6, 5)
    assert isinstance(vstack, ij.ImageStack)
    assert vstack.isVirtual() is True
    assert vstack.getSize() == 0
    with pytest.raises(NotImplementedError):
        vstack.duplicate()


# ------------------------------------------------------------------ ImagePlus


def test_imageplus_get_processor_and_set_stack_round_trip():
    imp = _gray_stack()
    assert imp.getProcessor() is not None
    assert imp.getChannelProcessor() is not None
    stack = ij.ImageStack(6, 5)
    stack.addSlice("one", np.ones((5, 6), dtype=np.uint8))
    imp.setStack("renamed", stack)
    assert imp.getTitle() == "renamed"
    assert imp.getStackSize() == 1


def test_imageplus_create_empty_stack_matches_the_image_size():
    empty = _gray_stack().createEmptyStack()
    assert (empty.getWidth(), empty.getHeight(), empty.getSize()) == (6, 5, 0)


def test_imageplus_lock_unlock_changes_and_file_info():
    imp = _gray_stack()
    assert imp.isLocked() is False
    assert imp.lock() is True
    assert imp.isLocked() is True
    imp.unlock()
    assert imp.isLocked() is False
    assert imp.isComposite() is False
    assert imp.changes is False
    imp.changes = True
    assert imp.changes is True
    assert imp.getFileInfo() is not None
    assert imp.getLuts() is not None


# ------------------------------------------------------------------ CompositeImage


def test_composite_image_defaults_to_color_mode_and_takes_active_channels():
    imp = ij.ImagePlus("c", np.zeros((2, 5, 6), dtype=np.uint8))
    imp.setDimensions(2, 1, 1)
    comp = ij.CompositeImage(imp)
    assert comp.getMode() == ij.CompositeImage.COLOR == 2
    assert comp.getModeAsString() == "color"
    assert comp.isComposite() is True
    assert comp.setActiveChannels("10")[:2] == [True, False]
    comp.setMode(ij.CompositeImage.COMPOSITE)
    assert comp.getMode() == 1
    assert comp.getChannelLut(1) is not None
    assert comp.getChannelProcessor(1) is not None


# ------------------------------------------------------------------ ShapeRoi


def test_shape_roi_is_composite_and_keeps_the_source_bounds():
    sr = ij_gui.ShapeRoi(ij_gui.Roi(0, 0, 10, 10))
    assert sr.getType() == ij_gui.Roi.COMPOSITE == 9
    assert sr.getBounds() == (0, 0, 10, 10)


def test_shape_roi_and_intersects_two_squares():
    sr = ij_gui.ShapeRoi(ij_gui.Roi(0, 0, 10, 10))
    other = ij_gui.ShapeRoi(ij_gui.Roi(5, 5, 10, 10))
    assert sr.and_(other).getBounds() == (5, 5, 5, 5)


def test_shape_roi_exposes_the_jython_keyword_spellings():
    sr = ij_gui.ShapeRoi(ij_gui.Roi(0, 0, 10, 10))
    other = ij_gui.ShapeRoi(ij_gui.Roi(5, 5, 10, 10))
    assert getattr(sr, "and")(other).getBounds() == (5, 5, 5, 5)
    assert getattr(ij_gui.ShapeRoi, "or") is ij_gui.ShapeRoi.or_
    assert getattr(ij_gui.ShapeRoi, "not") is ij_gui.ShapeRoi.not_


def test_shape_roi_or_unions_two_squares_and_get_rois_returns_wrappers():
    sr = ij_gui.ShapeRoi(ij_gui.Roi(0, 0, 10, 10))
    other = ij_gui.ShapeRoi(ij_gui.Roi(5, 5, 10, 10))
    assert sr.or_(other).getBounds() == (0, 0, 15, 15)
    assert all(isinstance(r, ij_gui.Roi) for r in sr.getRois())


# ------------------------------------------------------------------ TextRoi / Arrow


def test_text_roi_carries_its_text_and_justification_constants():
    t = ij_gui.TextRoi(1, 2, "hi")
    assert t.getText() == "hi"
    assert t.getJustification() == ij_gui.TextRoi.LEFT == 0
    t.setJustification(ij_gui.TextRoi.CENTER)
    assert t.getJustification() == 1 and ij_gui.TextRoi.RIGHT == 2
    t.setAngle(30.0)
    assert t.getAngle() == 30.0
    t.setAntiAlias(False)
    assert t.getAntiAlias() is False


def test_arrow_is_a_line_with_the_arrow_subtype_and_head_settings():
    a = ij_gui.Arrow(0, 0, 10, 10)
    assert isinstance(a, ij_gui.Line)
    assert a.getHeadSize() == 10.0
    a.setHeadSize(5.0)
    a.setStyle(ij_gui.Arrow.NOTCHED)
    a.setDoubleHeaded(True)
    assert (a.getHeadSize(), a.getStyle(), a.getDoubleHeaded()) == (5.0, 1, True)


def test_wrap_roi_dispatches_text_arrow_and_composite_subclasses():
    assert isinstance(_wrap.wrap_roi(ij_gui.TextRoi(1, 2, "q")._inner), ij_gui.TextRoi)
    assert isinstance(_wrap.wrap_roi(ij_gui.Arrow(0, 0, 5, 5)._inner), ij_gui.Arrow)
    composite = ij_gui.ShapeRoi(ij_gui.Roi(0, 0, 4, 4))._inner
    assert isinstance(_wrap.wrap_roi(composite), ij_gui.ShapeRoi)


# ------------------------------------------------------------------ Wand


def test_wand_outlines_a_square_block_and_exposes_its_points():
    pixels = np.zeros((8, 8), dtype=np.uint8)
    pixels[2:6, 2:6] = 255
    wand = ij_gui.Wand(pixels)
    wand.autoOutline(3, 3)
    assert wand.npoints > 0
    assert min(wand.xpoints[: wand.npoints]) == 2
    assert min(wand.ypoints[: wand.npoints]) == 2
    assert ij_gui.Wand.FOUR_CONNECTED == 4
    assert ij_gui.Wand.EIGHT_CONNECTED == 8
    assert ij_gui.Wand.LEGACY_MODE == 1


# ------------------------------------------------------------------ Plot / ProfilePlot


def test_plot_renders_an_imageplus_and_make_high_resolution_scales_it():
    plot = ij_gui.Plot("t", "x", "y", [1.0, 2.0, 3.0], [2.0, 4.0, 6.0])
    base = plot.getImagePlus()
    assert (base.getWidth(), base.getHeight()) == (696, 405)
    hi = plot.makeHighResolution("hi", 2.0)
    assert hi.getTitle() == "hi"
    assert (hi.getWidth(), hi.getHeight()) == (1392, 810)
    # The original plot is untouched by the high-resolution render.
    assert plot.getImagePlus().getWidth() == 696


def test_plot_accepts_points_colors_limits_legend_and_text():
    plot = ij_gui.Plot("t", "x", "y")
    plot.add("line", [1.0, 2.0, 3.0], [1.0, 4.0, 9.0])
    plot.addPoints([1.0, 2.0], [1.0, 4.0], ij_gui.Plot.CIRCLE)
    plot.setColor("red")
    plot.setLineWidth(2)
    plot.setLimits(0.0, 4.0, 0.0, 10.0)
    plot.addLegend("a\nb")
    plot.addText("hello", 1.0, 1.0)
    assert plot.getProcessor() is not None


def test_profile_plot_averages_a_rectangular_selection():
    data = np.arange(30, dtype=np.uint8).reshape(1, 5, 6)
    imp = ij.ImagePlus("p", data)
    imp.setRoi(0, 0, 6, 5)
    pp = ij_gui.ProfilePlot(imp)
    profile = list(pp.getProfile())
    assert profile[:3] == [12.0, 13.0, 14.0]
    assert (pp.getMin(), pp.getMax()) == (12.0, 17.0)
    assert isinstance(pp.getPlot(), ij_gui.Plot)


# ------------------------------------------------------------------ dialogs


def test_non_blocking_generic_dialog_is_a_generic_dialog():
    gd = ij_gui.NonBlockingGenericDialog("Title")
    assert isinstance(gd, ij_gui.GenericDialog)
    assert gd.getTitle() == "Title"
    gd.addNumericField("n", 3.0)


def test_wait_for_user_dialog_is_headless_and_reports_no_escape():
    d = ij_gui.WaitForUserDialog("Title", "message")
    assert (d.getTitle(), d.getText()) == ("Title", "message")
    assert d.wasShown() is False
    d.show()
    assert d.wasShown() is True
    assert d.escPressed() is False
    one_arg = ij_gui.WaitForUserDialog("just text")
    assert (one_arg.getTitle(), one_arg.getText()) == ("Action Required", "just text")


# ------------------------------------------------------------------ IJ additions


def test_ij_exposes_do_wand_and_set_paste_mode():
    from pyfiji.ij1 import blitter, roi as roi_module

    assert callable(ij.IJ.doWand)
    saved = roi_module.get_current_paste_mode()
    try:
        ij.IJ.setPasteMode("Add")
        assert roi_module.get_current_paste_mode() == blitter.ADD
        ij.IJ.setPasteMode("Copy")
        assert roi_module.get_current_paste_mode() == blitter.COPY
    finally:
        roi_module.set_paste_mode(saved)


def test_ij_all_lists_the_new_top_level_names():
    assert ij.__all__ == [
        "IJ",
        "CompositeImage",
        "ImagePlus",
        "ImageStack",
        "Macro",
        "Prefs",
        "VirtualStack",
        "WindowManager",
    ]
    for name in ("Arrow", "Plot", "ProfilePlot", "ShapeRoi", "TextRoi", "Wand"):
        assert name in ij_gui.__all__
