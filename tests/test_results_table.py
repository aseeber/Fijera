"""Tests for `ResultsTable.get_default_heading`, indexed `get_column`, and Summary window integration."""
from __future__ import annotations

import math
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pyfiji.ij1 import results_table as rt_mod, text_window  # noqa: E402
from pyfiji.ij1.results_table import DEFAULT_HEADINGS, MAX_COLUMNS, ResultsTable  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402


@pytest.fixture(autouse=True)
def _clean():
    yield
    text_window.show_listener = None
    WindowManager.reset()


def test_get_default_heading_matches_all_38_slots_and_returns_null_out_of_range():
    """`ResultsTable.getDefaultHeading(int)`, ResultsTable.java:1400-1405."""
    assert len(DEFAULT_HEADINGS) == 38
    for i, expected in enumerate(DEFAULT_HEADINGS):
        assert ResultsTable.get_default_heading(i) == expected
    assert ResultsTable.get_default_heading(-1) == "null"
    assert ResultsTable.get_default_heading(-100) == "null"
    assert ResultsTable.get_default_heading(len(DEFAULT_HEADINGS)) == "null"
    assert ResultsTable.get_default_heading(150) == "null"


def test_get_column_by_int_returns_none_or_float32_narrowed_copy():
    """`ResultsTable.getColumn(int)`, ResultsTable.java:335-346."""
    rt = ResultsTable()
    rt.set_default_headings()
    assert rt.get_column(ResultsTable.AREA) is None

    rt.increment_counter()
    rt.add_value(ResultsTable.AREA, 1.23456789)
    rt.add_value(ResultsTable.SKEWNESS, math.nan)
    rt.increment_counter()
    rt.add_value(ResultsTable.AREA, 2.5)
    rt.add_value(ResultsTable.SKEWNESS, -0.75)

    areas = rt.get_column(ResultsTable.AREA)
    assert areas == [float(np.float32(1.23456789)), 2.5]
    areas[0] = 999.0
    assert rt.get_column(ResultsTable.AREA)[0] == float(np.float32(1.23456789))

    skews = rt.get_column(ResultsTable.SKEWNESS)
    assert math.isnan(skews[0])
    assert skews[1] == -0.75

    assert rt.get_column(ResultsTable.MEAN) is None
    with pytest.raises(IndexError):
        rt.get_column(-1)
    with pytest.raises(IndexError):
        rt.get_column(MAX_COLUMNS)


@pytest.mark.parametrize("title", ["Summary", "Summary of stk.tif"])
def test_show_summary_registers_and_updates_window_manager_text_window(app, title):
    """`ResultsTable.show(title)` opens a `TextWindow` lookupable via `WindowManager.get_frame`."""
    from pyfiji.ui.text_window import TextWindow

    text_window.show_listener = TextWindow
    summary = ResultsTable()
    summary.increment_counter()
    summary.add_value("Slice", "slice-1")
    summary.add_value("Count", 3)
    summary.add_value("Total Area", 26.0)
    summary.show(title)

    frame = WindowManager.get_frame(title)
    assert frame is not None
    assert text_window.is_text_window(frame)
    stored = frame.get_text_panel().get_results_table()
    assert stored is not None
    assert stored.size() == 1
    assert stored.get_string_value("Slice", 0) == "slice-1"
    assert stored.get_value("Count", 0) == 3.0

    # A second row reuses and updates the open TextWindow.
    summary.increment_counter()
    summary.add_value("Slice", "slice-2")
    summary.add_value("Count", 0)
    summary.add_value("Total Area", 0.0)
    summary.show(title)

    assert WindowManager.get_frame(title) is frame
    assert frame.get_text_panel().get_line_count() == 2
    assert frame.get_text_panel().get_results_table().size() == 2
