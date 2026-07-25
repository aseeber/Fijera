"""Toolbar geometry, asserted through the recording Painter.

No display, no screenshot: the ops list is the drawing, so an off-by-one in a
bevel edge is a failing assertion rather than something you have to spot by eye
in a 4x crop.
"""
from recording_painter import RecordingPainter

from pyfiji.ij1 import toolbar as tb


def test_toolbar_is_609_by_31():
    assert (tb.TOOLBAR_W, tb.TOOLBAR_H) == (609, 31)


def test_button_x_shifts_the_custom_slots_left_by_21():
    assert tb.button_x(0) == 1
    assert tb.button_x(11) == 331
    assert tb.button_x(13) == 370          # 13*30+1 == 391, minus (30-9)
    assert tb.button_x(13) == 13 * tb.BUTTON_WIDTH + 1 - (tb.BUTTON_WIDTH
                                                          - tb.GAP_SIZE)


def test_the_dead_gap_hits_no_tool_at_all():
    assert tb.tool_at(359) == 11           # last real tool
    for x in range(360, 369):              # the 9 px gap
        assert tb.tool_at(x) is None
    assert tb.tool_at(369) == 13           # first custom slot, index 12 skipped


def test_bevel_edges_are_asymmetric_exactly_as_fill3drect_draws_them():
    """The four edges are NOT a rectangle. Left spans the full height, top is
    inset at both ends, bottom reaches one further right than top, right stops
    one short of the bottom. Toolbar.java:319-323."""
    p = RecordingPainter()
    tb._bevel(p, 0, 0, 30, 30, raised=True)
    assert p.of("line") == [
        ("line", 0, 0, 0, 29),             # left: full height
        ("line", 1, 0, 28, 0),             # top: inset both ends
        ("line", 1, 29, 29, 29),           # bottom: one further right than top
        ("line", 29, 0, 29, 28),           # right: one short of the bottom
    ]


def test_bevel_face_is_inset_by_one_on_every_side():
    p = RecordingPainter()
    tb._bevel(p, 5, 1, 30, 30, raised=True)
    assert p.of("fill_rect") == [("fill_rect", 6, 2, 28, 28)]


def test_pressed_bevel_swaps_the_light_and_dark_edges():
    raised, pressed = RecordingPainter(), RecordingPainter()
    tb._bevel(raised, 0, 0, 30, 30, raised=True)
    tb._bevel(pressed, 0, 0, 30, 30, raised=False)
    assert raised.colors() == [tb.TB_GRAY, tb.TB_BRIGHTER, tb.TB_EVEN_DARKER]
    assert pressed.colors() == [tb.TB_DARKER, tb.TB_EVEN_DARKER, tb.TB_BRIGHTER]


def test_antialiasing_is_off_for_bevels_and_on_for_icons():
    """ij1 gets crisp bevels AND smoothed diagonals from one Java2D pass
    (ANTIALIAS_ON plus the default STROKE_NORMALIZE). Reproducing that means
    exactly one transition, in that order."""
    p = RecordingPainter()
    tb.draw_toolbar(p)
    assert p.of("aa") == [("aa", False), ("aa", True)]

    first_icon = next(i for i, op in enumerate(p.ops) if op[0] == "aa" and op[1])
    bevel_lines = [i for i, op in enumerate(p.ops) if op[0] == "line"
                   and i < first_icon]
    assert len(bevel_lines) == 4 * (tb.NUM_BUTTONS - 1)      # 20 buttons, no gap


def test_toolbar_paints_its_own_background_first():
    p = RecordingPainter()
    tb.draw_toolbar(p)
    # ops[0] disables antialiasing, ops[1] sets the colour, ops[2] is the fill.
    assert p.ops[:3] == [("aa", False),
                         ("color", tb.BACKGROUND),
                         ("fill_rect", 0, 0, tb.TOOLBAR_W, tb.TOOLBAR_H)]


def test_every_tool_icon_draws_something():
    for index in tb.TOOL_ICONS:
        p = RecordingPainter()
        tb._icon(p, tb.TOOL_ICONS[index], 7, 7, (255, 255, 255), (0, 0, 0))
        drawn = [op for op in p.ops if op[0] != "color"]
        assert drawn, f"tool {index} ({tb.TOOL_NAMES[index]}) drew nothing"


def test_point_and_wand_icons_use_the_roi_colour():
    """Toolbar.java:417 and :428 call Roi.getColor() mid-icon."""
    from pyfiji.ij1.roi import ROI_COLOR
    for index in (6, 7):
        p = RecordingPainter()
        tb._icon(p, tb.TOOL_ICONS[index], 7, 7, (255, 255, 255), (0, 0, 0))
        assert ROI_COLOR in p.colors()


def test_more_tools_is_two_glyphs_at_19px_not_one_string():
    """Toolbar.java:144's icon string "C900T0d18>T6d18>" decodes through the 'T'
    handler (Toolbar.java:563-568) to two separate '>' glyphs at 19 px, offset 6 px
    apart — much larger than the rest of the strip."""
    p = RecordingPainter()
    tb.draw_toolbar(p)
    strings = p.of("string")
    assert len(strings) == 2
    assert [s[1] for s in strings] == [">", ">"]       # not one ">>" string
    assert strings[1][2] - strings[0][2] == 6          # the T0/T6 x offsets
    assert strings[0][3] == strings[1][3]              # same baseline
    assert p.of("font")[-1] == ("font", tb.MORE_TOOLS_FONT_SIZE, False)
    assert tb.MORE_TOOLS_FONT_SIZE == 19


def test_status_text_exists_for_every_built_in_tool():
    assert len(tb.TOOL_STATUS) == len(tb.TOOL_NAMES) == len(tb.TOOL_ICONS) == 12
