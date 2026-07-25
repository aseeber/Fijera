"""Font faces and — the part that was actually wrong — font *sizing*.

ADR 0003 pins Arial at pixel sizes. The bake-off used point sizes, making every
text dimension 4/3 too large, so these tests exist mostly to stop that returning:
`QFont(family, size)` and `setPointSize` both read size as points, and both are
one keystroke away from `setPixelSize`.

The numeric expectations come from parsing arial.ttf directly, not from Qt — see
docs/wayfinder/font-faces.md for the table.
"""
import pytest

from pyfiji.ij1 import fonts, menus

pytest.importorskip("PySide6")

from PySide6.QtGui import QFontInfo, QFontMetrics      # noqa: E402
from PySide6.QtWidgets import QApplication             # noqa: E402

from pyfiji.ui.fonts import ij_font, mono_font         # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def arial(app):
    if "Arial" not in [f for f in _families()]:
        pytest.skip("Arial not installed; metric expectations are Arial's")
    return True


def _families():
    from PySide6.QtGui import QFontDatabase
    return QFontDatabase.families()


def test_ij_font_sizes_in_pixels_not_points(app):
    """The whole point. 15 must mean a 15 px em, not 15 pt (= 20 px at 96 dpi)."""
    f = ij_font(15)
    assert QFontInfo(f).pixelSize() == 15


def test_point_sizing_would_have_been_wrong(app):
    """Documents the bug rather than trusting nobody reintroduces it."""
    from PySide6.QtGui import QFont
    wrong = QFont("Arial")
    wrong.setPointSize(15)
    assert QFontInfo(wrong).pixelSize() == 20        # 15 * 96/72
    assert QFontInfo(ij_font(15)).pixelSize() == 15


def test_arial_metrics_match_the_ttf_at_15px(app, arial):
    """Ground truth from arial.ttf: unitsPerEm 2048, hhea ascender 1854,
    descender 434, lineGap 67, advance('n') 1139. At a 15 px em that is
    13.58 / 3.18 / 17.25 / 8.34."""
    fm = QFontMetrics(ij_font(15))
    assert fm.ascent() == 14
    assert fm.descent() == 3
    assert fm.height() == 17
    assert fm.horizontalAdvance("n") == 8


def test_ui_family_preference_starts_at_arial():
    assert fonts.UI_FONT_FAMILIES[0] == "Arial"
    # Metric-compatible substitutes only — a generic family would change widths.
    assert "Liberation Sans" in fonts.UI_FONT_FAMILIES
    assert "SansSerif" not in fonts.UI_FONT_FAMILIES


def test_ui_font_resolves_to_a_metric_compatible_face(app):
    info = QFontInfo(ij_font(15))
    assert info.family() in fonts.UI_FONT_FAMILIES, (
        f"resolved to {info.family()!r}, which is not metric-compatible with Arial")


def test_ms_sans_serif_is_ruled_out_because_it_cannot_take_15px(app):
    """It is a raster font: a 15 px request snaps to a 16 px strike. This is why
    ADR 0003 rejects the face the bake-off used."""
    from PySide6.QtGui import QFont
    if "MS Sans Serif" not in _families():
        pytest.skip("MS Sans Serif not installed")
    f = QFont("MS Sans Serif")
    f.setPixelSize(15)
    assert QFontInfo(f).pixelSize() == 16
    assert QFontInfo(ij_font(15)).pixelSize() == 15


def test_mono_font_is_courier_not_the_ui_face(app):
    fam = QFontInfo(mono_font(12)).family()
    assert fam in fonts.MONO_FONT_FAMILIES


# -- the ij1 size rules ---------------------------------------------------
def test_menu_font_size_is_15_at_the_targets_settings():
    """menu.size=15 and no gui.scale key, both read from the team's IJ_Prefs.txt."""
    assert menus.menu_font_size() == 15
    assert menus.MENU_FONT_SIZE == 15


def test_menu_font_size_zero_means_the_java_default_of_13():
    assert menus.menu_font_size(pref_size=0) == 13


def test_menu_font_size_clamps_at_17_on_windows():
    """Menus.java:1698 — a workaround for a native menu bar that drops to 12
    above 17. The size it yields is what ij1 renders, so it is reproduced."""
    assert menus.menu_font_size(pref_size=24) == 17
    assert menus.menu_font_size(pref_size=17) == 17
    assert menus.menu_font_size(pref_size=16) == 16


def test_menu_font_size_floor_of_7():
    assert menus.menu_font_size(pref_size=3) == 7


def test_menu_font_size_scales_with_java_rounding():
    """Math.round is floor(x+0.5); Python's round() is banker's rounding. At
    scale 1.5 an 11 px preference gives 16.5, which Java takes to 17 and round()
    takes to 16."""
    assert menus.menu_font_size(pref_size=11, scale=1.5) == 17
    assert round(11 * 1.5) == 16           # what the wrong primitive gives


def test_not_checking_size_resets_to_13_when_scaled():
    """Menus.java:1692 — `if (scale>1.0 && !checkSize) size = 13;`, which throws
    away the preference entirely. 13 * 1.5 = 19.5 -> 20, and the 17 clamp is
    skipped because checkSize is false."""
    assert menus.menu_font_size(pref_size=15, scale=1.5, check_size=False) == 20


def test_info_line_is_12_not_9():
    """An absence, not a literal: at scale 1.0 ImageWindow.drawInfo sets no font
    and inherits the Graphics default, which the JDK fixes at Dialog 12."""
    assert fonts.INFO_LINE_FONT_SIZE == 12
