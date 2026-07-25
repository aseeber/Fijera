"""ij1's macro-tool icon language, asserted through the recording Painter.

Every expected value here is either read off ij1's own source (Toolbar.java:496-612)
or measured from Fiji's render — `docs/wayfinder/toolbar-fiji-609x31.png`. The
places this language is easy to get wrong are the ones with their own test: the
base-24 digits, the two different polygon terminators, the magic `C123`, and the
final character never being executed.
"""
import pytest
from recording_painter import RecordingPainter

from pyfiji import fiji_toolset
from pyfiji.ij1 import toolbar as tb


# -- v(), the digit reader ------------------------------------------------
def test_icon_digits_are_base_24_not_hexadecimal():
    """'a'-'n' run 10-23, so 'n' is 23. Reading these as hex caps them at 15 and
    silently truncates every coordinate above it."""
    assert tb.icon_digit("0") == 0
    assert tb.icon_digit("9") == 9
    assert tb.icon_digit("a") == 10
    assert tb.icon_digit("f") == 15        # where hex would stop
    assert tb.icon_digit("n") == 23        # but ij1 keeps going
    assert len("0123456789abcdefghijklmn") == 24


def test_unknown_digits_read_as_zero_like_ij1s_default():
    """ij1's v() has `default: return 0`, which is why Fiji's own `Cboo` typo
    renders as a colour instead of failing."""
    assert tb.icon_digit("o") == 0         # one past 'n'
    assert tb.icon_digit("Z") == 0
    assert tb.icon_digit(" ") == 0


# -- the command loop ----------------------------------------------------
def test_a_command_in_the_final_character_is_never_executed():
    """Toolbar.java:520 checks the length BEFORE the switch, so a trailing
    command is read and dropped. 'D' needs two digits; with none it must not draw."""
    p = RecordingPainter()
    tb.draw_icon_string(p, "D", 0, 0)
    assert p.of("fill_rect") == []


def test_a_leading_space_is_a_no_op():
    """Five of Fiji's six icon strings begin with a space, which lands on ij1's
    `default: break`. It must not consume a digit or shift the icon."""
    spaced = tb.draw_icon_string(RecordingPainter(), " L1234", 0, 0)
    bare = RecordingPainter()
    tb.draw_icon_string(bare, "L1234", 0, 0)
    p = RecordingPainter()
    tb.draw_icon_string(p, " L1234", 0, 0)
    assert spaced is True
    assert p.of("line") == bare.of("line")


def test_an_external_icon_reference_draws_nothing():
    """The `icon:` form loads a PNG from macros/toolsets/icons/, which PyFiji has
    no tree for. It must decline rather than draw something wrong."""
    p = RecordingPainter()
    assert tb.draw_icon_string(p, "icon:wand.png", 0, 0) is False
    assert p.ops == []


# -- individual commands -------------------------------------------------
def test_line_reads_its_four_digits_in_order():
    """Toolbar.java:538 is drawLine(x+v(), y+v(), x+v(), y+v()) and relies on
    left-to-right argument evaluation. Reordering the reads silently scrambles it."""
    p = RecordingPainter()
    tb.draw_icon_string(p, "L1234x", 100, 200)
    assert p.of("line") == [("line", 101, 202, 103, 204)]


def test_dot_is_one_pixel_at_scale_one():
    p = RecordingPainter()
    tb.draw_icon_string(p, "D45x", 10, 20)
    assert p.of("fill_rect") == [("fill_rect", 14, 25, 1, 1)]


def test_base_adjustments_are_cumulative_not_re_based():
    """'B' and 'N' mutate x/y for everything that follows — unlike the built-in
    icons' 'OFF' op, which re-bases from the origin each time."""
    p = RecordingPainter()
    tb.draw_icon_string(p, "B11B22D00x", 0, 0)
    # 1+2 = 3 on both axes, then a dot at +0,+0
    assert p.of("fill_rect") == [("fill_rect", 3, 3, 1, 1)]
    n = RecordingPainter()
    tb.draw_icon_string(n, "B55N23D00x", 0, 0)
    assert n.of("fill_rect") == [("fill_rect", 3, 2, 1, 1)]


def test_colour_digits_are_multiplied_by_16_and_clamped():
    """'C037' is (0,48,112), not (0,3,7). 'n' is 23, and 23*16 = 368, which ij1
    clamps to 255."""
    p = RecordingPainter()
    tb.draw_icon_string(p, "C037Cnnnx", 0, 0)
    assert ("color", (0, 48, 112)) in p.ops
    assert ("color", (255, 255, 255)) in p.ops


def test_c123_means_the_foreground_colour_not_rgb_16_32_48():
    """A magic triple in ij1 (Toolbar.java:533). ij1's own bundled Flood Fill
    icon uses it, so reading it as a literal colour would draw the wrong thing."""
    p = RecordingPainter()
    tb.draw_icon_string(p, "C123x", 0, 0, fg=(11, 22, 33))
    assert ("color", (11, 22, 33)) in p.ops
    assert ("color", (16, 32, 48)) not in p.ops


def test_polyline_stops_at_a_zero_in_either_coordinate():
    """Toolbar.java:542-548 breaks on x2==0 OR y2==0, which is why no point after
    the first may sit on an axis. Different rule from the polygon commands."""
    p = RecordingPainter()
    tb.draw_icon_string(p, "P112233045x", 0, 0)
    assert p.of("polyline") == [("polyline", ((1, 1), (2, 2), (3, 3)))]


def test_polygon_needs_both_coordinates_zero_and_more_than_two_points():
    """Toolbar.java:553-559 — so (0,0) is a legal vertex while only two points
    are in hand. 'G' outlines, 'H' fills."""
    g = RecordingPainter()
    tb.draw_icon_string(g, "G11223300x", 0, 0)
    assert g.of("draw_polygon") == [("draw_polygon", ((1, 1), (2, 2), (3, 3)))]
    h = RecordingPainter()
    tb.draw_icon_string(h, "H11223300x", 0, 0)
    assert h.of("polygon") == [("polygon", ((1, 1), (2, 2), (3, 3)))]


def test_text_takes_minus_two_on_x_and_plus_one_on_the_size():
    """Toolbar.java:563-568: x2 = x+v()-2, size = v()*10+v()+1. The same handler
    the pre-existing More Tools transcription was derived from."""
    p = RecordingPainter()
    tb.draw_icon_string(p, "T0b11D", 0, 0)
    assert p.of("font") == [("font", 12, False)]      # 1*10 + 1 + 1
    assert p.of("string") == [("string", "D", -2, 11)]


def test_rect_fill_oval_and_filled_oval_each_read_four_digits():
    p = RecordingPainter()
    tb.draw_icon_string(p, "R1234F1234O1234V1234x", 0, 0)
    assert p.of("rect") == [("rect", 1, 2, 3, 4)]
    assert p.of("fill_rect") == [("fill_rect", 1, 2, 3, 4)]
    assert p.of("oval") == [("oval", 1, 2, 3, 4)]
    assert p.of("fill_oval") == [("fill_oval", 1, 2, 3, 4)]


def test_lowercase_o_is_a_filled_oval_too():
    """ij1 aliases 'V' and 'o' to fillOval (Toolbar.java:525). 'o' is also not a
    valid digit, so the two roles never collide."""
    p = RecordingPainter()
    tb.draw_icon_string(p, "o1234x", 0, 0)
    assert p.of("fill_oval") == [("fill_oval", 1, 2, 3, 4)]


# -- the triangle --------------------------------------------------------
def test_a_menu_tool_gets_the_triangle_at_the_base_adjusted_origin():
    """Toolbar.java:580-583 positions it from the current x/y, so a 'B' earlier in
    the string moves the triangle too."""
    p = RecordingPainter()
    tb.draw_icon_string(p, "B22L1234x", 0, 0, has_menu=True)
    assert ("line", 2 + 15, 2 + 16, 2 + 19, 2 + 16) in p.ops


def test_no_triangle_without_a_menu():
    p = RecordingPainter()
    tb.draw_icon_string(p, "L1234x", 0, 0, has_menu=False)
    assert ("color", tb.TB_TRIANGLE) not in p.ops


# -- Fiji's measured toolset --------------------------------------------
def test_fiji_fills_slots_13_to_18_and_leaves_19_empty():
    """Measured from the running install. Slot 19 is CUSTOM7 and is genuinely
    unfilled, which is why it is absent rather than present-and-blank."""
    assert sorted(fiji_toolset.MACRO_TOOLS) == [13, 14, 15, 16, 17, 18]
    assert 19 not in fiji_toolset.MACRO_TOOLS


def test_only_the_three_menu_tools_carry_a_triangle():
    """Measured from the reference render, not inferred from the macro file."""
    menu = {s for s, (_, _, m) in fiji_toolset.MACRO_TOOLS.items() if m}
    assert menu == {13, 14, 15}


def test_the_developer_menu_icon_draws_d_e_v_as_three_separate_glyphs():
    """`C037T0b11DT7b09eTcb09v` — a 12 px 'D' then two 10 px glyphs, which is why
    the toolbar shows "Dev" and not a single string."""
    icon = fiji_toolset.MACRO_TOOLS[13][1]
    p = RecordingPainter()
    tb.draw_icon_string(p, icon, 0, 0)
    assert p.of("string") == [("string", "D", -2, 11),
                              ("string", "e", 5, 11),
                              ("string", "v", 10, 11)]
    assert p.of("font") == [("font", 12, False), ("font", 10, False),
                            ("font", 10, False)]


@pytest.mark.parametrize("slot", sorted(fiji_toolset.MACRO_TOOLS))
def test_every_fiji_icon_string_parses_and_draws_something(slot):
    p = RecordingPainter()
    assert tb.draw_icon_string(p, fiji_toolset.MACRO_TOOLS[slot][1], 0, 0) is True
    assert p.ops, "icon string produced no drawing at all"


def test_draw_toolbar_places_macro_icons_one_pixel_in_from_the_builtins():
    """Toolbar.java:351-354 enters drawIcon at x+1,y+1 for custom slots only."""
    p = RecordingPainter()
    tb.draw_toolbar(p, macro_tools={13: ("D00x", False)})
    ox = 13 * tb.BUTTON_WIDTH + tb.OFFSET - (tb.BUTTON_WIDTH - tb.GAP_SIZE)
    assert ("fill_rect", ox + 1, tb.OFFSET + 1, 1, 1) in p.ops


def test_the_line_tools_triangle_sits_one_pixel_up_and_left_of_the_others():
    """Regression guard. ij1 leaves xOffset/yOffset at (x-1,y-1) when it calls
    drawTriangle for the LINE icon (Toolbar.java:392-399), so this one triangle is
    at +15,+15 where every other is at +16,+16. PyFiji reset the offset here and
    drew it a pixel low; caught by diffing against Fiji's own render."""
    p = RecordingPainter()
    tb._icon(p, tb.TOOL_ICONS[4], 0, 0, (255, 255, 255), (0, 0, 0))
    assert ("line", 15, 15, 19, 15) in p.ops
    assert ("line", 16, 16, 20, 16) not in p.ops


# -- status text ---------------------------------------------------------
def test_custom_tool_status_trims_the_suffix_ij1s_way():
    assert tb.macro_tool_status("Developer Menu Tool") == "Developer Menu"
    assert tb.macro_tool_status("LUT Menu Tool") == "LUT Menu"
    assert tb.macro_tool_status("Pencil Tool") == "Pencil Tool"
    assert (tb.macro_tool_status("Abort Macro or Plugin Action Tool")
            == "Abort Macro or Plugin Tool")
