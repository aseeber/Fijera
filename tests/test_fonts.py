"""Font faces and — the part that was actually wrong — font *sizing*.

ADR 0003 pins Arial at pixel sizes. The bake-off used point sizes, making every
text dimension 4/3 too large, so these tests exist mostly to stop that returning:
`QFont(family, size)` and `setPointSize` both read size as points, and both are
one keystroke away from `setPixelSize`.

The numeric expectations come from parsing arial.ttf directly, not from Qt — see
docs/wayfinder/font-faces.md for the table.
"""
import pytest

from pyfiji import fiji_status_bar as fsb
from pyfiji.ij1 import fonts, imagej, menus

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


# --------------------------------------------------------------------------
# What FontMetrics reports, which is not what the face says (#18)
# --------------------------------------------------------------------------
# The numbers on the right of every equality below came out of Fiji's own JVM via
# `jjs` -- `tools/java_text_ref.js` runs the same JDK -- so these are assertions
# against the target and not against PyFiji's previous answers.


def test_the_metrics_slots_are_the_three_fontconfig_names_them():
    """fontconfig.properties:189 `sequence.allfonts=alphabetic/default,dingbats,symbol`,
    with `allfonts.dingbats=Wingdings` and `allfonts.symbol=Symbol` at lines 40 and 42.
    Fifteen slots exist on this desktop; only these three define metrics."""
    for family in ("SansSerif", "Dialog", "Monospaced", "Serif"):
        slots = fonts.METRICS_SLOTS[family]
        assert len(slots) == 3
        assert slots[1:] == ("Wingdings", "Symbol")
    assert fonts.METRICS_SLOTS["SansSerif"][0] == "Arial"
    assert fonts.METRICS_SLOTS["Monospaced"][0] == "Courier New"
    assert fonts.METRICS_SLOTS["Serif"][0] == "Times New Roman"


def test_the_ascent_comes_from_symbol_and_not_from_the_face_that_draws():
    """The finding, in one assertion. `StrikeMetrics.merge` takes the max per term,
    so `SansSerif`'s ascent is Symbol's 2059 rather than Arial's 1854 -- a face whose
    glyphs ij1 never draws. The line gap is Arial's, because Symbol has none."""
    assert fonts.metrics_em("SansSerif") == (2059, 450, 67)
    assert fonts.METRICS_SLOTS_2048["Arial"] == (1854, 434, 67)
    assert fonts.METRICS_SLOTS_2048["Symbol"] == (2059, 450, 0)
    # Each term is merged independently, which is visible in Monospaced: Symbol's
    # ascent over Courier New's much deeper descent, and no line gap from either.
    assert fonts.metrics_em("Monospaced") == (2059, 615, 0)
    assert fonts.metrics_em("Serif") == (2059, 450, 87)
    # A physical name is passed straight through -- what ij1 gets from a font dialog.
    assert fonts.metrics_em("Arial") == (1854, 434, 67)


def test_segoe_ui_symbol_is_taller_still_and_correctly_absent():
    """The near miss worth pinning. `allfonts.symbols=Segoe UI Symbol` -- plural --
    is 2210/2048 and would give an ascent of 17 at 15 px. It belongs to the fallback
    sequences, not to `sequence.allfonts`, so it contributes nothing."""
    assert "Segoe UI Symbol" not in fonts.METRICS_SLOTS_2048
    for slots in fonts.METRICS_SLOTS.values():
        assert "Segoe UI Symbol" not in slots
    assert fonts.java_font_metrics(15)[0] == 16          # not the 17 it would give


def test_font_metrics_at_every_size_ij1_asks_for():
    """Java2D's own answers, from Fiji's JVM. The four sizes ij1 draws chrome at
    plus the two the transcription already names."""
    assert fonts.java_font_metrics(9) == (9, 2, 1, 12)
    assert fonts.java_font_metrics(10) == (11, 3, 0, 14)
    assert fonts.java_font_metrics(12) == (13, 3, 0, 16)
    assert fonts.java_font_metrics(13) == (14, 3, 1, 18)
    assert fonts.java_font_metrics(15) == (16, 4, 0, 20)
    assert fonts.java_font_metrics(19) == (20, 5, 0, 25)
    # And Monospaced, which TextWindow's row height comes from (TextCanvas.java:45).
    assert fonts.java_font_metrics(12, "Monospaced") == (13, 4, 0, 17)
    # And the face itself, which is 2 px shorter at 15 px and is NOT the target.
    assert fonts.java_font_metrics(15, "Arial") == (14, 4, 0, 18)


def test_the_round_up_has_a_dead_zone_rather_than_being_a_ceiling():
    """`roundingUpValue = 0.95f` (FontDesignMetrics.java:118). At 9 px the float
    ascent is 9.0483, and a true ceiling would give 10; the 0.05 dead zone gives 9.
    At 10 px it is 10.0537 and the same dead zone gives 11. That pair is the whole
    behaviour, and either a plain ceiling or a plain round gets one of them wrong."""
    assert fonts.java_font_metrics(9)[0] == 9            # ceil would say 10
    assert fonts.java_font_metrics(10)[0] == 11          # round would say 10


def test_leading_is_a_residual_and_height_is_two_terms_not_three():
    """FontDesignMetrics.java:566-588. Leading is the difference of two rounded
    sums, so it is not monotone in the line gap: 13 px has a *smaller* float leading
    than 15 px and reports 1 where 15 px reports 0."""
    a13, d13, l13, h13 = fonts.java_font_metrics(13)
    a15, d15, l15, h15 = fonts.java_font_metrics(15)
    assert (l13, l15) == (1, 0)
    assert h13 == a13 + d13 + l13 == 18
    assert h15 == a15 + d15 + l15 == 20
    # And rounding the three terms separately would give 15 px a height of 21.
    assert h15 != int(0.95 + 2059 * 15 / 2048) + int(0.95 + 450 * 15 / 2048) \
        + int(0.95 + 67 * 15 / 2048)


def test_the_scaling_is_linear_so_no_size_needs_its_own_measurement():
    """No grid-fitting anywhere in it -- which is why hinting moves none of this
    (#17 measured that separately) and why the rule is arithmetic and not a table.
    Checked as a property rather than a table: every size 1..64 recomputed from the
    per-2048 triple by hand."""
    for family in ("SansSerif", "Monospaced", "Serif", "Arial"):
        asc, desc, gap = fonts.metrics_em(family)
        for size in range(1, 65):
            below = int(0.95 + (desc + gap) * size / 2048)
            want = (int(0.95 + asc * size / 2048),
                    int(0.95 + desc * size / 2048))
            got = fonts.java_font_metrics(size, family)
            assert got[0] == want[0], (family, size)
            assert got[1] == want[1], (family, size)
            assert got[3] == want[0] + below, (family, size)


def test_qts_vertical_metrics_are_not_java2ds_at_any_size_ij1_uses(app, arial):
    """The gap this exists to close, asserted so it cannot quietly vanish and be
    assumed away. Qt reports the *face*, correctly; ij1's layout uses the composite.
    """
    for size in (9, 10, 12, 13, 15, 19):
        fm = QFontMetrics(ij_font(size))
        java = fonts.java_font_metrics(size)
        assert (fm.ascent(), fm.descent(), fm.height()) != (java[0], java[1], java[3])
        assert fm.ascent() < java[0]
        # Qt does agree with Arial's own advances, which is #17's finding, not this
        # one -- so the divergence is vertical only.
    assert QFontMetrics(ij_font(15)).ascent() == 14
    assert fonts.java_font_metrics(15)[0] == 16


def test_the_status_labels_baseline_is_swings_arithmetic(app, arial):
    """ij1's status line is a JLabel (ImageJ.java:113,177), so its baseline is
    `box/2 - height/2 + ascent` with both divisions truncating -- 9 - 9 + 14 = 14 in
    the 18 px box Fiji's own status panel measures at."""
    assert fonts.swing_label_baseline(18, 13) == 14
    assert fonts.swing_label_baseline(fsb.LABEL_H, imagej.STATUS_FONT_SIZE) == 14
    # The two divisions are separate, and that is visible at an odd box height:
    # dividing the difference once -- with Java's truncation, which is what a
    # transcription would reach for -- gives 14 where Swing gives 13.
    assert fonts.swing_label_baseline(17, 13) == 13
    assert int((17 - 18) / 2) + 14 == 14
