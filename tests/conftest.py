"""Test configuration.

Deliberately does NOT force QT_QPA_PLATFORM=offscreen, which was the obvious
first instinct. The offscreen QPA plugin ships no font database on Windows: a
request for "MS Sans Serif" 15 pt resolves to family '' at size -1, Qt
substitutes a much wider fallback, and the main window measures 976 px instead of
609. Every font-dependent measurement is therefore meaningless offscreen —
including the one ADR 0002's toolkit choice rests on.

So the Qt tests run on the native platform. Nothing is shown: widgets are
constructed but never `show()`n, so no window appears and the suite stays quiet.
Tests that need real font metrics guard on the font resolving and skip with a
reason if it does not — that is the `real_fonts` fixture below. It lives here
rather than in one test file because two now need it: the main window's 609 px and
the menu bar's item widths against Fiji's native bar.
"""
import contextlib
import threading

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QFontInfo                       # noqa: E402
from PySide6.QtWidgets import QApplication                # noqa: E402

from pyfiji.ij1 import fonts, menus                       # noqa: E402
from pyfiji.ui.fonts import ij_font                       # noqa: E402


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@contextlib.contextmanager
def lock_held_elsewhere(imp):
    """Hold `imp`'s lock on another thread for the body of the `with`.

    **Needed because ij1's lock is reentrant** (`ImagePlus.java:199-201`): a second
    `lock()` on the *same* thread increments a counter and returns True, so
    `imp.lock()` followed by running a command in the same test does not produce a
    refused lock — it produces a successful nested one, and the command converts.
    Two tests asserted a refusal that way before #32 made the distinction exist, and
    both were checking the right thing about a path that cannot reach it.
    """
    acquired, release = threading.Event(), threading.Event()

    def hold():
        assert imp.lock() is True
        acquired.set()
        release.wait(5)
        imp.unlock()

    t = threading.Thread(target=hold, daemon=True)
    t.start()
    assert acquired.wait(5), "the holding thread never took the lock"
    try:
        yield
    finally:
        release.set()
        t.join(5)


@pytest.fixture
def lock_elsewhere():
    """`lock_held_elsewhere` as a fixture, for tests that prefer injection."""
    return lock_held_elsewhere


@pytest.fixture(scope="session")
def real_fonts(app):
    """Skip, loudly, when the platform cannot supply ij1's menu font.

    Without this the suite would quietly assert a fallback font's metrics and
    report a passing test that measured nothing.
    """
    f = ij_font(menus.menu_font_size())
    info = QFontInfo(f)
    if info.pixelSize() != menus.menu_font_size() or not info.family():
        pytest.skip(f"no font database: {fonts.UI_FONT_FAMILIES[0]} "
                    f"{menus.menu_font_size()}px resolved to "
                    f"{info.family()!r} at {info.pixelSize()}px")
    if info.family() not in fonts.UI_FONT_FAMILIES:
        pytest.skip(f"no metric-compatible face: resolved to {info.family()!r}")
    return f
