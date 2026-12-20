"""UX tests for CommandFinderWindow: live theme, clear button, rich row tooltips."""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")
shiboken6 = pytest.importorskip("shiboken6")

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QCloseEvent, QKeyEvent, QShowEvent
from PySide6.QtWidgets import QApplication

from pyfiji.ij1 import command_finder as ij1_cf, menus
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui import command_finder as ui_cf, theme
from pyfiji.ui.command_finder import CommandFinderWindow


def _drain_deferred_deletes(qapp: QApplication) -> None:
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    qapp.processEvents()


def _send_key(target, key: int, modifiers: Qt.KeyboardModifiers = Qt.NoModifier) -> None:
    event = QKeyEvent(QEvent.KeyPress, key, modifiers)
    QApplication.sendEvent(target, event)


def _is_subscribed(callback) -> bool:
    return any(ref() == callback for ref in theme._subscribers)


@pytest.fixture
def qapp():
    inst = QApplication.instance()
    if inst is None:
        inst = QApplication([])
    return inst


@pytest.fixture(autouse=True)
def _isolate_state(qapp):
    WindowManager.reset()
    theme.reset_theme(qapp, clear_snapshot=True)
    yield
    WindowManager.reset()
    theme.reset_theme(qapp, clear_snapshot=True)
    _drain_deferred_deletes(qapp)


def test_live_theme_light_dark_round_trip_and_contrast(qapp):
    dark = theme.DARK_THEME
    for name, fg, bg in (
        ("window_text/window", dark.palette_window_text, dark.palette_window),
        ("status_text/window", dark.status_text, dark.palette_window),
        ("text/base", dark.palette_text, dark.palette_base),
        ("text/alt_base", dark.palette_text, dark.palette_alternate_base),
        ("button_text/button", dark.palette_button_text, dark.palette_button),
        ("button_text/hover", dark.palette_button_text, dark.palette_midlight),
        ("hl_text/hl", dark.palette_highlighted_text, dark.palette_highlight),
        ("tooltip_text/tooltip_base", dark.palette_tooltip_text, dark.palette_tooltip_base),
    ):
        assert theme.contrast_ratio(fg, bg) >= theme.TEXT_CONTRAST, name

    win = CommandFinderWindow()
    try:
        assert win.width() == 640
        assert _is_subscribed(win.apply_theme)
        assert win.styleSheet() == ""
        assert win.prompt.styleSheet() == ""
        assert win.table.styleSheet() == ""
        assert win.run_button.styleSheet() == ""
        assert win.close_button.styleSheet() == ""
        assert win.match_label.styleSheet() == ""

        theme.apply_theme("dark", qapp)
        base_css = f"rgb({dark.palette_base[0]}, {dark.palette_base[1]}, {dark.palette_base[2]})"
        text_css = f"rgb({dark.palette_text[0]}, {dark.palette_text[1]}, {dark.palette_text[2]})"
        btn_css = (
            f"rgb({dark.palette_button[0]}, {dark.palette_button[1]}, {dark.palette_button[2]})"
        )
        status_css = f"rgb({dark.status_text[0]}, {dark.status_text[1]}, {dark.status_text[2]})"

        assert base_css in win.prompt.styleSheet()
        assert text_css in win.prompt.styleSheet()
        assert base_css in win.table.styleSheet()
        assert "QHeaderView::section" in win.table.styleSheet()
        assert btn_css in win.table.styleSheet()
        assert btn_css in win.run_button.styleSheet()
        assert btn_css in win.close_button.styleSheet()
        assert status_css in win.match_label.styleSheet()
        assert win.width() == 640

        theme.apply_theme("light", qapp)
        assert win.styleSheet() == ""
        assert win.prompt.styleSheet() == ""
        assert win.table.styleSheet() == ""
        assert win.run_button.styleSheet() == ""
        assert win.close_button.styleSheet() == ""
        assert win.match_label.styleSheet() == ""
        assert win.width() == 640
    finally:
        win.close()
        win.deleteLater()


def test_constructed_in_dark_mode_uses_current_spec(qapp):
    theme.apply_theme("dark", qapp)
    win = CommandFinderWindow()
    try:
        dark = theme.current_spec()
        assert dark.name == "dark"
        win_css = (
            f"rgb({dark.palette_window[0]}, {dark.palette_window[1]}, {dark.palette_window[2]})"
        )
        assert win_css in win.styleSheet()
        assert "QHeaderView::section" in win.table.styleSheet()
        assert win.width() == 640
    finally:
        win.close()
        win.deleteLater()


def test_unsubscribe_on_close_resubscribe_on_show_and_deleted_guard(qapp):
    win = CommandFinderWindow()
    assert _is_subscribed(win.apply_theme)

    QApplication.sendEvent(win, QShowEvent())
    assert _is_subscribed(win.apply_theme)
    QApplication.sendEvent(win, QCloseEvent())
    assert not _is_subscribed(win.apply_theme)

    # Theme changes while closed do not touch the closed widget.
    theme.apply_theme("dark", qapp)
    assert win.styleSheet() == ""

    # Reopening the reused window re-subscribes and syncs to current_spec().
    QApplication.sendEvent(win, QShowEvent())
    assert _is_subscribed(win.apply_theme)
    assert "QHeaderView::section" in win.table.styleSheet()

    # Deleted C++ wrapper survives direct and broadcast apply_theme calls.
    win.close()
    win.deleteLater()
    _drain_deferred_deletes(qapp)
    assert not shiboken6.isValid(win)
    win.apply_theme(theme.DARK_THEME)
    theme.apply_theme("light", qapp)
    theme.apply_theme("dark", qapp)


def test_clear_button_enabled_and_single_esc_still_closes(qapp, monkeypatch):
    win = CommandFinderWindow()
    try:
        total = win.row_count()
        assert win.prompt.isClearButtonEnabled() is True
        assert win.match_label.text() == f"{total} command(s)"

        win.search("8-bit")
        assert win.row_count() == 3
        assert win.match_label.text() == "3 command(s)"

        # Clearing the prompt restores all rows and keeps match_label exact.
        win.prompt.setText("")
        assert win.row_count() == total
        assert win.match_label.text() == f"{total} command(s)"

        # Single Escape closes even when prompt is non-empty.
        win.search("8-bit")
        assert win.prompt.text() == "8-bit"
        closes: list[str] = []
        orig_close = win.close
        monkeypatch.setattr(win, "close", lambda: (closes.append("closed"), orig_close())[-1])
        _send_key(win.prompt, Qt.Key_Escape)
        assert len(closes) == 1
    finally:
        win.close()
        win.deleteLater()


def test_rich_item_tooltips_with_and_without_shortcuts(qapp, monkeypatch):
    before_shortcuts = dict(menus.shortcuts())
    win = CommandFinderWindow()
    try:
        assert win.row_count() > 0
        actions = ij1_cf.command_actions()
        found_with_shortcut = False
        found_without_shortcut = False

        for r in range(win.row_count()):
            cmd = win.table.item(r, 0).text()
            ca = actions[cmd]
            tip = win.table.item(r, 0).toolTip()
            assert cmd in tip
            if ca.menu_location:
                assert f"Menu: {ca.menu_location}" in tip
            if ca.class_command:
                assert f"Class: {ca.class_command}" in tip
            # Every cell on the row carries the same rich tooltip.
            for c in range(win.table.columnCount()):
                assert win.table.item(r, c).toolTip() == tip
            if "Shortcut: " in tip:
                found_with_shortcut = True
                if cmd == "Undo":
                    assert "Shortcut: Ctrl+Z" in tip
            else:
                found_without_shortcut = True

        assert found_with_shortcut
        assert found_without_shortcut
        assert dict(menus.shortcuts()) == before_shortcuts

        # Shifted and function-key shortcuts format cleanly when present.
        sample = {
            menus.VK_Z: "Undo",
            ord("B") + 200: "Brightness/Contrast...",
            menus.VK_F1: "Help",
        }
        monkeypatch.setattr(menus, "shortcuts", lambda: sample)
        lookup = ui_cf._shortcut_lookup()
        assert lookup["Undo"] == "Ctrl+Z"
        assert lookup["Brightness/Contrast..."] == "Ctrl+Shift+B"
        assert lookup["Help"] == "F1"

        win.search("Undo")
        assert win.row_count() == 1
        undo_tip = win.table.item(0, 0).toolTip()
        assert "Menu: Edit" in undo_tip
        assert "Shortcut: Ctrl+Z" in undo_tip
        assert "Class: " in undo_tip

        win.search("8-bit")
        assert win.row_count() == 3
        for r in range(3):
            cmd = win.table.item(r, 0).text()
            tip = win.table.item(r, 0).toolTip()
            assert "Shortcut:" not in tip
            assert f"Menu: {actions[cmd].menu_location}" in tip
    finally:
        win.close()
        win.deleteLater()


def test_no_public_method_collision_with_ij1_command_finder():
    ij1_public = {
        name for name in dir(ij1_cf)
        if not name.startswith("_") and callable(getattr(ij1_cf, name))
    }
    ui_public = {
        name for name in CommandFinderWindow.__dict__
        if not name.startswith("_") and callable(CommandFinderWindow.__dict__[name])
    }
    assert ui_public.isdisjoint(ij1_public)
