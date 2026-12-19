"""Zero-Qt, pure-offline regression tests for the 5 IJ1 `GenericDialog.was_canceled` property call sites (`w120-1`)."""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (
    commands,
    curve_fitter,
    fitter,
    gel_analyzer,
    macro,
    macro_builtins_array_table as arr_tbl,
    text_window,
)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ArrayPlanes, ImagePlus
from pyfiji.ij1.window_manager import WindowManager


def _make_imp(title: str = "test.tif") -> ImagePlus:
    arr = np.zeros((1, 1, 1, 64, 64), dtype=np.uint8)
    return ImagePlus(title, ArrayPlanes(arr), image_type=GRAY8)


def test_generic_dialog_was_canceled_is_property() -> None:
    assert isinstance(GenericDialog.was_canceled, property)


def test_commands_close_all_uses_was_canceled_property(monkeypatch) -> None:
    imp = _make_imp("unsaved.tif")
    imp.changes = True
    monkeypatch.setattr(IJ, "macro_running", lambda: False)
    monkeypatch.setattr(WindowManager, "get_id_list", lambda: [imp.id])
    monkeypatch.setattr(WindowManager, "get_image", lambda image_id: imp if image_id == imp.id else None)

    macro.reset_abort()
    try:
        # Canceled path: keeps image open and marked changed, and aborts macro.
        monkeypatch.setattr(
            GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", True)
        )
        assert commands.close_all() is False
        assert imp.changes is True
        assert macro.aborted() is True
    finally:
        macro.reset_abort()

    # OK path: clears changes and closes image.
    closed: list[int] = []
    orig_close = imp.close

    def _track_close() -> None:
        closed.append(imp.id)
        orig_close()

    monkeypatch.setattr(imp, "close", _track_close)
    monkeypatch.setattr(
        GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", False)
    )
    assert commands.close_all() is True
    assert imp.changes is False
    assert closed == [imp.id]
    assert macro.aborted() is False


def test_curve_fitter_settings_dialog_uses_was_canceled_property(monkeypatch) -> None:
    # Canceled path: leaves solver settings untouched and aborts macro.
    cf_cancel = curve_fitter.CurveFitter([0.0, 1.0, 2.0, 3.0], [1.0, 2.0, 5.0, 10.0])
    cf_cancel.fit_type = curve_fitter.POLY2
    cf_cancel.num_params = 3
    cf_cancel.initial_params = np.array([1.0, 0.0, 1.0], dtype=np.float64)
    orig_iters = cf_cancel.get_max_iterations()
    orig_restarts = cf_cancel.get_restarts()

    macro.reset_abort()
    try:
        monkeypatch.setattr(
            GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", True)
        )
        cf_cancel._settings_dialog()
        assert cf_cancel.get_max_iterations() == orig_iters
        assert cf_cancel.get_restarts() == orig_restarts
        assert macro.aborted() is True
    finally:
        macro.reset_abort()

    # OK path: updates max_iterations and max_restarts from dialog fields.
    nums = iter([0.5, 0.5, 1.0, 500.0, 1.0, 8.0])
    monkeypatch.setattr(
        GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", False)
    )
    monkeypatch.setattr(GenericDialog, "get_next_number", lambda self: next(nums))
    cf_ok = curve_fitter.CurveFitter([0.0, 1.0, 2.0, 3.0], [1.0, 2.0, 5.0, 10.0])
    cf_ok.do_fit(curve_fitter.POLY2, show_settings=True)
    assert cf_ok.get_max_iterations() == 500
    assert cf_ok.get_restarts() == 1
    assert macro.aborted() is False


def test_fitter_get_equation_uses_was_canceled_property(monkeypatch) -> None:
    monkeypatch.setattr(fitter, "equation", fitter.DEFAULT_EQUATION)
    model = fitter.Fitter()

    macro.reset_abort()
    try:
        # Canceled path: returns None without modifying equation, and aborts macro.
        monkeypatch.setattr(
            GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", True)
        )
        assert model.get_equation() is None
        assert fitter.equation == fitter.DEFAULT_EQUATION
        assert macro.aborted() is True
    finally:
        macro.reset_abort()

    # OK path: updates and returns the entered formula.
    monkeypatch.setattr(
        GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", False)
    )
    monkeypatch.setattr(GenericDialog, "get_next_string", lambda self: "y = a*x")
    assert model.get_equation() == "y = a*x"
    assert fitter.equation == "y = a*x"
    assert macro.aborted() is False


def test_gel_analyzer_select_first_lane_uses_was_canceled_property(monkeypatch) -> None:
    monkeypatch.setattr(gel_analyzer, "is_vertical", True)
    monkeypatch.setattr(gel_analyzer, "show_lane_dialog", True)
    monkeypatch.setattr(gel_analyzer, "first_rect", None)
    monkeypatch.setattr(gel_analyzer, "n_lanes", 0)
    monkeypatch.setattr(gel_analyzer, "save_n_lanes", 0)
    monkeypatch.setattr(gel_analyzer, "gel", None)
    monkeypatch.setattr(gel_analyzer, "save_id", 0)
    monkeypatch.setattr(gel_analyzer, "overlay", None)
    monkeypatch.setattr(gel_analyzer, "x", list(gel_analyzer.x))
    monkeypatch.setattr(IJ, "alt_key_down", lambda: False)

    imp = _make_imp("gel.tif")
    wide_rect = (4, 4, 34, 16)
    ga = gel_analyzer.GelAnalyzer()

    macro.reset_abort()
    try:
        # Canceled path: leaves one-shot flag True, skips overlay, and aborts macro.
        monkeypatch.setattr(
            GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", True)
        )
        ga.select_first_lane(imp, wide_rect)
        assert gel_analyzer.show_lane_dialog is True
        assert gel_analyzer.n_lanes == 0
        assert imp.get_overlay() is None
        assert macro.aborted() is True
    finally:
        macro.reset_abort()

    # OK path: spends one-shot flag, switches to horizontal lanes, installs overlay.
    monkeypatch.setattr(
        GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", False)
    )
    ga.select_first_lane(imp, wide_rect)
    assert gel_analyzer.show_lane_dialog is False
    assert gel_analyzer.is_vertical is False
    assert gel_analyzer.n_lanes == 1
    assert imp.get_overlay() is not None
    assert macro.aborted() is False


def test_text_window_rename_uses_was_canceled_property(monkeypatch) -> None:
    class _FakeTable:
        def __init__(self) -> None:
            self.shown: list[str] = []

        def show(self, title: str) -> None:
            self.shown.append(title)

    class _FakeTextPanel:
        def __init__(self, table: _FakeTable, title: str) -> None:
            self._table = table
            self._title = title

        def get_results_table(self) -> _FakeTable:
            return self._table

        def set_title(self, title: str) -> None:
            self._title = title

    class _FakeWindow:
        def __init__(self, panel: _FakeTextPanel, title: str) -> None:
            self._panel = panel
            self._title = title

        def get_text_panel(self) -> _FakeTextPanel:
            return self._panel

        def get_title(self) -> str:
            return self._title

        def set_title(self, title: str) -> None:
            self._title = title

    table = _FakeTable()
    panel = _FakeTextPanel(table, "OrigTable")
    win = _FakeWindow(panel, "OrigTable")
    monkeypatch.setitem(arr_tbl._NAMED_TABLES, "OrigTable", table)
    monkeypatch.setattr(arr_tbl, "_NAMED_TABLES", dict(arr_tbl._NAMED_TABLES))

    macro.reset_abort()
    try:
        # Canceled path: leaves title and table registry untouched, and aborts macro.
        monkeypatch.setattr(
            GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", True)
        )
        text_window.rename(win)
        assert win.get_title() == "OrigTable"
        assert "OrigTable" in arr_tbl._NAMED_TABLES
        assert macro.aborted() is True
    finally:
        macro.reset_abort()

    # OK path: renames window, text panel, and table registry entry.
    monkeypatch.setattr(
        GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", False)
    )
    monkeypatch.setattr(GenericDialog, "get_next_string", lambda self: "RenamedTable")
    text_window.rename(win)
    assert win.get_title() == "RenamedTable"
    assert panel._title == "RenamedTable"
    assert "OrigTable" not in arr_tbl._NAMED_TABLES
    assert arr_tbl._NAMED_TABLES["RenamedTable"] is table
    assert table.shown == ["RenamedTable"]
    assert macro.aborted() is False
