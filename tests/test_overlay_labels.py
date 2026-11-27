"""`Image > Overlay > Labels...` (`ij.plugin.OverlayLabels`) — #318, landed in #650 (R2).

Under ADR 0007's #650 addendum (Ruling R2, #646), `ImagePlus.overlay` is `ij1.overlay.Overlay`
and carries all five label properties (`label`, `drawNames`, `drawBackgrounds`, `labelColor`,
`labelFont`). `OverlayLabels` is now registered in `MENU_ROWS` / `MENU_COMMAND`, `MENU_GAPS`
is empty, and clicking or driving `Labels...` under macro options runs the full dialog and
listener (`OverlayLabels.java:11-120`).
"""
from __future__ import annotations

import pathlib
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                      # noqa: E402
from pyfiji.ij1 import (                                         # noqa: E402
    analyzer, colors, executer, macro, overlay as overlay_module, overlay_labels,
)
from pyfiji.ij1.image_plus import ImagePlus                      # noqa: E402
from pyfiji.ij1.overlay import Overlay                           # noqa: E402
from pyfiji.ij1.roi import Roi                                   # noqa: E402
from pyfiji.ij1.window_manager import WindowManager              # noqa: E402

LABEL = "Labels..."

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """Restore process-wide `default_overlay`, `analyzer._draw_labels`, and macro options."""
    saved_default = overlay_labels.default_overlay.duplicate()
    saved_analyzer = analyzer._draw_labels                       # noqa: SLF001
    yield
    overlay_labels.default_overlay = saved_default
    analyzer.draw_labels(saved_analyzer)
    macro.set_options(None)


def _lines(relative):
    """One file of the pinned tree as a 1-based line list, or a skip."""
    path = IJ1 / relative
    if not path.exists():
        pytest.skip(f"pinned ij1 tree not unpacked: {path}")
    return [""] + path.read_text(encoding="utf-8", errors="replace").splitlines()


def _shown_image(overlay=None):
    """A small 8-bit image in the window manager, as the front one, with an optional overlay."""
    WindowManager.reset()
    imp = ImagePlus.from_array("t.tif", np.zeros((32, 32), np.uint8))
    imp.overlay = overlay
    WindowManager.set_temp_current_image(imp)
    return imp


# ---------------------------------------------------------------------------
# 1. Row registration: Labels... is live in MENU_ROWS / MENU_COMMAND
# ---------------------------------------------------------------------------

def test_labels_is_registered_in_menu_rows_and_runs_overlay_labels():
    assert overlay_labels.MENU_ROWS == {LABEL: ""}
    assert overlay_labels.MENU_COMMAND is overlay_labels.OverlayLabels
    assert overlay_labels.MENU_GAPS == {}
    assert LABEL not in executer.MECHANISM_GAPS
    factory, arg = executer.COMMANDS[LABEL]
    assert factory is overlay_labels.OverlayLabels
    assert arg == ""


def test_the_row_is_not_claimed_by_the_class_next_door():
    from pyfiji.ij1 import overlay_commands                      # noqa: PLC0415

    assert LABEL not in overlay_commands.MENU_ROWS
    assert LABEL not in overlay_commands.MENU_GAPS
    assert not hasattr(overlay_commands, "create_overlay")


# ---------------------------------------------------------------------------
# 2. Binding order and committed command-effects.tsv:245 invariant
# ---------------------------------------------------------------------------

def test_run_binds_images_overlay_or_default_overlay():
    imp = _shown_image(overlay=[Roi(4, 4, 8, 8)])
    assert isinstance(imp.overlay, Overlay)
    macro.set_options("color=white font=12")
    plugin = overlay_labels.OverlayLabels()
    plugin.run("")
    assert plugin.overlay is imp.overlay

    _shown_image(overlay=None)
    macro.set_options("color=white font=12")
    other = overlay_labels.OverlayLabels()
    other.run("")
    assert other.overlay is overlay_labels.default_overlay


def test_command_effects_invariant_cell_under_default_macro_options():
    """`docs/wayfinder/command-effects.tsv:245` is invariant; running unchanged moves nothing."""
    row = {r["label"]: r for r in cs.effects()}[LABEL]
    assert "ovl=1:4,4,8,8" in row["pre_a"], row["pre_a"]
    assert "ovl=1:4,4,8,8" in row["pre_b"], row["pre_b"]
    assert row["tier"] == "invariant"
    assert row["after_a"] == "-" and row["obs_a"] == "-"
    assert row["after_b"] == "-" and row["obs_b"] == "-"
    assert row["outcome_a"] == "OK" and row["outcome_b"] == "OK"

    imp = _shown_image(overlay=[Roi(4, 4, 8, 8)])
    draws = []
    imp.repaint_listener = draws.append
    analyzer.draw_labels(True)
    macro.set_options("color=white font=12")
    executer.Executer(LABEL).run()

    assert imp.overlay.get_draw_labels() is False
    assert imp.overlay.get_draw_names() is False
    assert imp.overlay.get_draw_backgrounds() is False
    assert imp.overlay.get_label_color() is None
    assert imp.overlay.get_label_font() is None
    assert analyzer._draw_labels is True                         # noqa: SLF001
    assert draws == [], "unchanged dialog skips the write block and does not repaint"


# ---------------------------------------------------------------------------
# 3. Changed options sync overlay, default_overlay, analyzer._draw_labels, and imp.draw()
# ---------------------------------------------------------------------------

def test_changed_macro_options_sync_overlay_defaults_analyzer_and_repaint():
    imp = _shown_image(overlay=[Roi(4, 4, 8, 8, name="spot1")])
    draws = []
    imp.repaint_listener = draws.append
    analyzer.draw_labels(False)

    macro.set_options("color=red font=14 show use draw bold")
    executer.Executer(LABEL).run()

    ovl = imp.overlay
    assert ovl.get_draw_labels() is True
    assert ovl.get_draw_names() is True
    assert ovl.get_draw_backgrounds() is True
    assert ovl.get_label_color() == colors.RED
    assert ovl.get_label_font() == ("SansSerif", "BOLD", 14)

    # Copy-back to default_overlay (:37-43)
    assert overlay_labels.default_overlay.get_draw_labels() is True
    assert overlay_labels.default_overlay.get_draw_names() is True
    assert overlay_labels.default_overlay.get_draw_backgrounds() is True
    assert overlay_labels.default_overlay.get_label_color() == colors.RED
    assert overlay_labels.default_overlay.get_label_font() == ("SansSerif", "BOLD", 14)

    # Sync to Analyzer.drawLabels (:94) and repaint (:109)
    assert analyzer._draw_labels is True                         # noqa: SLF001
    assert draws == [imp]


def test_disabling_labels_syncs_analyzer_draw_labels_false():
    ovl = Overlay(Roi(4, 4, 8, 8))
    ovl.draw_labels(True)
    imp = _shown_image(overlay=ovl)
    analyzer.draw_labels(True)

    # Color & font unchanged (white, 12), Show labels unchecked -> changes=True, showLabels=False
    macro.set_options("color=white font=12")
    executer.Executer(LABEL).run()

    assert imp.overlay.get_draw_labels() is False
    assert analyzer._draw_labels is False                        # noqa: SLF001
    assert overlay_labels.default_overlay.get_draw_labels() is False


# ---------------------------------------------------------------------------
# 4. `:88-92` one-directional checkbox tick
# ---------------------------------------------------------------------------

def test_color_size_or_ticking_names_forces_show_labels_and_ticks_checkbox_zero():
    """`OverlayLabels.java:88-92` ticks checkbox 0 on color/size change or ticking Use names."""
    # Case A: color changed alone turns labels on and ticks checkbox 0
    imp = _shown_image(overlay=[Roi(4, 4, 8, 8)])
    macro.set_options("color=yellow font=12")
    plugin = overlay_labels.OverlayLabels()
    plugin.run("")
    assert imp.overlay.get_draw_labels() is True
    assert plugin.gd.get_checkboxes()[0].state is True

    # Case B: font size changed alone turns labels on and ticks checkbox 0
    imp2 = _shown_image(overlay=[Roi(4, 4, 8, 8)])
    macro.set_options("color=white font=18")
    plugin2 = overlay_labels.OverlayLabels()
    plugin2.run("")
    assert imp2.overlay.get_draw_labels() is True
    assert imp2.overlay.get_label_font() == ("SansSerif", "PLAIN", 18)
    assert plugin2.gd.get_checkboxes()[0].state is True

    # Case C: ticking Use names turns labels on and ticks checkbox 0
    imp3 = _shown_image(overlay=[Roi(4, 4, 8, 8)])
    macro.set_options("color=white font=12 use")
    plugin3 = overlay_labels.OverlayLabels()
    plugin3.run("")
    assert imp3.overlay.get_draw_labels() is True
    assert imp3.overlay.get_draw_names() is True
    assert plugin3.gd.get_checkboxes()[0].state is True


def test_unticking_use_names_is_one_directional_and_does_not_force_show_labels():
    """`(showNames && !showNames2)` at `:88` does not re-enable `showLabels` when unticking."""
    ovl = Overlay(Roi(4, 4, 8, 8))
    ovl.draw_labels(True)
    ovl.draw_names(True)
    imp = _shown_image(overlay=ovl)

    # Untick BOTH show and use, leaving color=white & font=12 unchanged:
    # showNames goes True -> False, so (showNames && !showNames2) is False and showLabels stays False.
    macro.set_options("color=white font=12")
    plugin = overlay_labels.OverlayLabels()
    plugin.run("")
    assert imp.overlay.get_draw_names() is False
    assert imp.overlay.get_draw_labels() is False


# ---------------------------------------------------------------------------
# 5. Pinned-source checks (five fields, FONT_SIZES, `:88-92`, Analyzer sync)
# ---------------------------------------------------------------------------

def test_the_five_properties_and_twelve_overlay_methods_match_pinned_source():
    src = _lines("gui/Overlay.java")
    declared = [src[n].strip() for n in range(15, 20)]
    assert declared == [
        "private boolean label;",
        "private boolean drawNames;",
        "private boolean drawBackgrounds;",
        "private Color labelColor;",
        "private Font labelFont;",
    ]
    for name in ("draw_labels", "draw_names", "draw_backgrounds",
                 "get_draw_labels", "get_draw_names", "get_draw_backgrounds",
                 "set_label_color", "get_label_color",
                 "set_label_font", "set_label_font_size", "get_label_font",
                 "create"):
        assert hasattr(overlay_module.Overlay, name), name

    names = ("label", "drawNames", "drawBackgrounds", "labelColor", "labelFont")
    pattern = re.compile(r"\b(" + "|".join(names) + r")\b")
    methods, current = set(), None
    for line in src[1:]:
        signature = re.match(r"\s*(public|private|protected)[\w\s\[\]<>,]*\s(\w+)\s*\(", line)
        if signature:
            current = signature.group(2)
        if current and pattern.search(line):
            methods.add(current)
    assert len(methods) == 12, sorted(methods)


def test_the_offered_sizes_and_source_lines_match_pinned_source():
    line = _lines("plugin/OverlayLabels.java")[12]
    quoted = [part for i, part in enumerate(line.split('"')) if i % 2 == 1]
    assert tuple(quoted) == overlay_labels.FONT_SIZES

    src = _lines("plugin/OverlayLabels.java")
    assert src[51].strip() == "fontSize = 12;"
    assert src[52].strip() == "Font font = overlay.getLabelFont();"
    assert src[88].strip() == "if ((showNames&&!showNames2) || colorChanged || sizeChanged) {"
    assert src[93].strip() == "overlay.drawLabels(showLabels);"
    assert src[94].strip() == "Analyzer.drawLabels(showLabels);"


# ---------------------------------------------------------------------------
# 6. createOverlay copies default_overlay's properties
# ---------------------------------------------------------------------------

def test_create_overlay_is_a_fresh_overlay_copying_default_properties():
    overlay_labels.default_overlay.draw_labels(True)
    overlay_labels.default_overlay.draw_backgrounds(True)
    overlay_labels.default_overlay.set_label_color(colors.CYAN)
    overlay_labels.default_overlay.set_label_font(("SansSerif", "BOLD", 14))

    made = overlay_labels.create_overlay()
    assert isinstance(made, Overlay)
    assert made == []
    assert made is not overlay_labels.default_overlay
    assert made.get_draw_labels() is True
    assert made.get_draw_backgrounds() is True
    assert made.get_label_color() == colors.CYAN
    assert made.get_label_font() == ("SansSerif", "BOLD", 14)


def test_add_selection_reaches_create_overlay_and_produces_overlay_instance():
    from pyfiji.ij1 import overlay_commands                      # noqa: PLC0415

    imp = _shown_image(overlay=None)
    imp.roi = Roi(2, 2, 3, 3)
    overlay_commands.add_selection()
    assert isinstance(imp.overlay, Overlay)
    assert len(imp.overlay) == 1
    assert imp.overlay[0].bounds_rect() == (2, 2, 3, 3)
    assert overlay_labels.default_overlay == []
