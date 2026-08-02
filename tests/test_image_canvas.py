"""The coordinate maths, which has no visual output to eyeball and so has to be
asserted. Every case here is one the transcription could plausibly have got wrong
and would not look obviously broken."""
import math

from pyfiji.ij1 import image_canvas as ic


def test_zoom_ladder_is_23_exact_rungs():
    assert len(ic.ZOOM_LEVELS) == 23
    assert ic.ZOOM_LEVELS[0] == 1 / 72
    assert ic.ZOOM_LEVELS[-1] == 32
    assert 1.0 in ic.ZOOM_LEVELS
    assert ic.ZOOM_LEVELS == sorted(ic.ZOOM_LEVELS)


def test_zoom_steps_land_on_rungs_and_clamp():
    assert ic.higher_zoom(1.0) == 1.5
    assert ic.lower_zoom(1.0) == 0.75
    assert ic.higher_zoom(32) == 32          # clamped, not extrapolated
    assert ic.lower_zoom(1 / 72) == 1 / 72


def test_off_screen_x_truncates_toward_zero_not_floor():
    """The distinction only bites off the left/top edge while zoomed in, which
    is exactly where it is easy to miss."""
    assert ic.off_screen_x(0, -1, 2.0) == 0
    assert math.floor(-1 / 2.0) == -1        # what // or math.floor would give
    # Positives agree, so a test that only used positives would pass either way.
    assert ic.off_screen_x(0, 5, 2.0) == 2


def test_off_screen_x2_is_floor_plus_half_not_bankers_rounding():
    assert ic.off_screen_x2(0, 1, 2.0) == 1
    assert round(1 / 2.0) == 0               # Python rounds .5 to even
    assert ic.off_screen_x2(0, 5, 2.0) == 3
    assert round(5 / 2.0) == 2               # and again, differently


def test_adjust_source_rect_adds_the_pixel_that_closes_the_seam():
    """100 px of canvas at 3x needs 34 source pixels, not 33: 33*3 == 99 leaves
    a 1 px strip down the right edge unpainted."""
    x, y, w, h = ic.adjust_source_rect(3.0, 500, 500, 100, 100, 1000, 1000)
    assert (w, h) == (34, 34)
    assert w * 3.0 >= 100
    assert int(math.floor(100 / 3.0 + 0.5)) == 33      # the uncorrected value


def test_adjust_source_rect_clamps_inside_the_image():
    x, y, w, h = ic.adjust_source_rect(0.5, 0, 0, 100, 100, 120, 120)
    assert (x, y) == (0, 0)
    assert w <= 120 and h <= 120


def test_screen_x_inverts_off_screen_x_at_integer_mags():
    for mag in (1.0, 2.0, 4.0):
        for ox in (0, 7, 63):
            assert ic.off_screen_x(0, ic.screen_x(0, ox, mag), mag) == ox


# --------------------------------------------------------------------------
# The second popup, its eight rows, and the four arms that choose between
# them — ImageCanvas.java:1304-1334 and :1801-1826 (#104)
# --------------------------------------------------------------------------

from pyfiji.ij1 import roi as ij1_roi


def _rect(x=8, y=8, w=20, h=16, **kw):
    return ij1_roi.Roi(x=x, y=y, width=w, height=h, **kw)


def test_the_roi_popup_is_eight_rows_no_separator_and_fijis_own_order():
    popup = ic.roi_popup_menu()
    assert popup.item_count == 8
    assert [i.label for i in popup.items] == [
        "ROI Properties... ", "Roi Defaults...", "Add to Overlay",
        "Add to ROI Manager", "Duplicate...", "Fit Spline", "Create Mask", "Measure"]
    assert not any(i.separator for i in popup.items)


def test_three_of_the_eight_rows_send_a_command_their_label_is_not():
    """`addPopupItem`'s `if (command!=null) mi.setActionCommand(command)` (`:1820-1821`).

    The other five leave it null, and AWT then reports the *label* — which is why the
    measured `action` column is empty on five rows rather than repeating them.
    """
    popup = ic.roi_popup_menu()
    sends = {i.label: ic.popup_item_command(i) for i in popup.items}
    assert {l: c for l, c in sends.items() if c != l} == {
        "ROI Properties... ": "Properties... ",
        "Add to Overlay": "Add Selection...",
        "Add to ROI Manager": "Add to Manager"}
    assert sum(1 for i in popup.items if i.action_command is None) == 5


def test_every_row_carries_ij_as_its_listener_and_not_the_installer():
    """Which is what makes `imp` null on this surface — see `main_window._popup_imp`."""
    from pyfiji.ij1 import macro_installer, menus
    popup = ic.roi_popup_menu()
    assert all(i.listener == menus.LISTENER_IMAGEJ for i in popup.items)
    assert not any(i.listener == macro_installer.LISTENER for i in popup.items)


def test_the_roi_popup_is_a_different_object_from_the_image_popup():
    """`new PopupMenu()` at `:1805` against `Menus.popup` — two objects, and the
    difference is the whole of `ImageJ.actionPerformed`'s `imp` decision."""
    from pyfiji.ij1 import menus
    installed = menus.install_popup_menu()
    mine = ic.roi_popup_menu()
    assert mine is not installed
    assert all(i.parent is mine for i in mine.items)


def test_a_right_click_inside_a_selection_gets_the_roi_popup_and_outside_it_the_images():
    assert ic.popup_for(_rect(), 10, 10, 0) == ic.ROI_POPUP
    assert ic.popup_for(_rect(), 40, 10, 0) == ic.IMAGE_POPUP
    assert ic.popup_for(None, 10, 10, 0) == ic.IMAGE_POPUP


def test_the_far_edges_of_the_box_are_outside_it_and_that_is_the_measured_boundary():
    """`roi.contains` is a half-open box, measured at all eight neighbours of a
    `Roi(8,8,20,16)` in `docs/wayfinder/roi-popup-env.tsv`. The near corner is in, the
    far corner is out — so a click on the outline's right or bottom edge gets the
    *image* popup, which is the sort of thing nobody would notice by eye."""
    r = _rect()
    assert ic.popup_for(r, 8, 8, 0) == ic.ROI_POPUP
    assert ic.popup_for(r, 27, 23, 0) == ic.ROI_POPUP
    for ox, oy in ((28, 8), (8, 24), (7, 8), (8, 7), (27, 24), (28, 23)):
        assert ic.popup_for(r, ox, oy, 0) == ic.IMAGE_POPUP, (ox, oy)


def test_alt_or_shift_sends_the_click_past_the_roi_popup():
    """`!(e.isAltDown()||e.isShiftDown())` (`:1320`) — the one way to reach the image
    popup with the cursor inside a selection."""
    r = _rect()
    assert ic.popup_for(r, 10, 10, 0, alt=True) == ic.IMAGE_POPUP
    assert ic.popup_for(r, 10, 10, 0, shift=True) == ic.IMAGE_POPUP
    assert ic.popup_for(r, 10, 10, 0, alt=True, shift=True) == ic.IMAGE_POPUP


def test_the_brush_tool_gets_no_popup_at_all_and_needs_all_three_conditions():
    """`:1315-1316` — a composite ROI, the oval tool, and a brush size above zero.
    Measured: `Toolbar.OVAL` is 1 and `getBrushSize()` is 0 unless the oval tool's own
    option turned the brush on, so the arm is off by default."""
    from pyfiji.ij1 import toolbar
    comp = _rect(type=ij1_roi.COMPOSITE)
    assert ic.popup_for(comp, 10, 10, toolbar.OVAL, brush_size=5) == ic.BRUSH_TOOL
    # Drop one condition at a time; each one alone puts the click back on a popup.
    assert ic.popup_for(comp, 10, 10, toolbar.OVAL, brush_size=0) == ic.ROI_POPUP
    assert ic.popup_for(comp, 10, 10, toolbar.RECTANGLE, brush_size=5) == ic.ROI_POPUP
    assert ic.popup_for(_rect(), 10, 10, toolbar.OVAL, brush_size=5) == ic.ROI_POPUP


def test_a_polygon_still_being_constructed_is_finalised_instead_of_showing_a_popup():
    """`:1317-1319` — three types and one state, and the arm's *work* is two
    `handleMouseUp` calls, so the verdict has to be distinguishable from the brush
    arm's bare return rather than folded into it."""
    for t in (ij1_roi.POLYGON, ij1_roi.POLYLINE, ij1_roi.ANGLE):
        r = _rect(type=t, state=ij1_roi.CONSTRUCTING)
        assert ic.popup_for(r, 10, 10, 0) == ic.FINALISE_POLYGON
        assert ic.popup_for(_rect(type=t, state=ij1_roi.NORMAL), 10, 10, 0) == ic.ROI_POPUP
    # A rectangle mid-drag is CONSTRUCTING too and is *not* in the three types.
    assert ic.popup_for(_rect(state=ij1_roi.CONSTRUCTING), 10, 10, 0) == ic.ROI_POPUP


def test_the_brush_arm_is_tested_before_the_constructing_one():
    """Order matters where both could fire: a composite ROI under the brush returns
    with no popup and without finalising anything."""
    from pyfiji.ij1 import toolbar
    both = _rect(type=ij1_roi.COMPOSITE, state=ij1_roi.CONSTRUCTING)
    assert ic.popup_for(both, 10, 10, toolbar.OVAL, brush_size=5) == ic.BRUSH_TOOL


# ---- the fourth door: the 1000 ms long click, ImageCanvas.java:1243-1269 ----

def test_the_long_click_delay_is_ij1s_measured_thousand_milliseconds():
    assert ic.LONG_CLICK_DELAY_MS == 1000


def test_a_long_press_on_an_unchanged_selection_raises_the_popup():
    r = _rect()
    assert ic.long_click_outcome(r, r, False, 0) == (False, True)


def test_a_long_press_that_moved_the_selection_raises_nothing():
    assert ic.long_click_outcome(_rect(), _rect(x=9), False, 0) == (False, False)
    assert ic.long_click_outcome(_rect(), _rect(w=21), False, 0) == (False, False)
    assert ic.long_click_outcome(_rect(), None, False, 0) == (False, False)


def test_moving_a_handle_is_never_unchanged_however_equal_the_box_is():
    """`state!=Roi.MOVING_HANDLE` is the first clause of `unchanged` (`:1259`), and it
    is checked against the ROI as it is *now* — so a handle drag that happens to end
    where it began still counts as changed."""
    r = _rect()
    assert ic.long_click_outcome(r, _rect(state=ij1_roi.MOVING_HANDLE), False, 0) \
        == (False, False)


def test_a_polygon_gaining_vertices_in_place_is_changed_even_with_the_same_box():
    """`size2==size1` (`:1261`) and `!(size2>1 && state==CONSTRUCTING)` (`:1262`) are
    two clauses, not one: the first catches a vertex added outside the old bounds and
    the second a polygon still being clicked out inside them."""
    before = _rect(type=ij1_roi.POLYGON, xs=(8, 27, 8), ys=(8, 8, 23))
    same_box_more_points = _rect(type=ij1_roi.POLYGON, xs=(8, 27, 8, 20),
                                 ys=(8, 8, 23, 15))
    assert ic.long_click_outcome(before, same_box_more_points, False, 0) == (False, False)
    still_going = _rect(type=ij1_roi.POLYGON, xs=(8, 27, 8), ys=(8, 8, 23),
                        state=ij1_roi.CONSTRUCTING)
    assert ic.long_click_outcome(before, still_going, False, 0) == (False, False)


def test_a_long_press_with_no_selection_before_deletes_the_one_it_found():
    """`if (roi1==null) imp.deleteRoi()` (`:1265`) — a press that made a degenerate ROI
    tidies it away *and* raises the popup, which is the ordinary long-click on bare
    image. `size2<=1` is the point ROI a click makes; `empty` is the zero-sized box a
    drag of no distance makes."""
    assert ic.long_click_outcome(None, None, False, 0) == (True, True)
    assert ic.long_click_outcome(None, _rect(w=0, h=0), False, 0) == (True, True)
    assert ic.long_click_outcome(None, _rect(type=ij1_roi.POINT, xs=(4,), ys=(4,)),
                                 False, 0) == (True, True)
    # A real selection dragged out from nothing is neither: no delete, no popup.
    assert ic.long_click_outcome(None, _rect(), False, 0) == (False, False)


def test_a_cursor_that_moved_deletes_the_stray_roi_but_raises_no_popup():
    """The two outcomes are decided by different tests — `:1265` for the delete and
    `:1266` for the popup — so a moved cursor must not suppress the tidy-up."""
    assert ic.long_click_outcome(None, None, True, 0) == (True, False)
    assert ic.long_click_outcome(_rect(), _rect(), True, 0) == (False, False)


def test_the_hand_tool_is_the_one_tool_that_never_long_clicks():
    """`Toolbar.getToolId()!=Toolbar.HAND` (`:1266`), measured as 12. It is a
    *different* exclusion from the magnifier's, which is `raises_popup_menu`'s."""
    from pyfiji.ij1 import toolbar
    r = _rect()
    assert toolbar.HAND == 12 != toolbar.MAGNIFIER
    assert ic.long_click_outcome(r, r, False, toolbar.HAND) == (False, False)
    assert ic.long_click_outcome(r, r, False, toolbar.MAGNIFIER) == (False, True)


# ---- what the mutation pass found missing (#104) ----

import csv
import io
import pathlib

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"


def _reference():
    """`docs/wayfinder/roi-popup.tsv` — the eight rows as the running Fiji reported them.

    Read with `csv` and **no stripping**: the first row's label and its action command both
    end in a space, and that space is the only thing separating `Edit ▸ Selection ▸
    Properties... ` from `Image ▸ Properties...`.
    """
    with io.open(WAYFINDER / "roi-popup.tsv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def test_the_transcribed_rows_are_the_measured_rows_column_by_column():
    """The reference against the transcription, per row and per column.

    Four columns and four different claims, which is why they are asserted separately
    rather than as one zipped tuple: `idx` is *where the row is*, `label` is *what it
    says*, `action` is *what it sends*, and `trailing` is the one row whose label ends in a
    space. A mutation pass found the middle two unasserted — a reference row could move or
    lose its action command and nothing here noticed, because the sequence comparison in
    `tools/command_survey.py` reads the file's own order and never its `idx`.
    """
    ref = _reference()
    ours = ic.roi_popup_menu().items
    assert len(ref) == len(ours) == 8

    assert [r["idx"] for r in ref] == [str(i) for i in range(8)], "idx is the position"
    assert [r["label"] for r in ref] == [i.label for i in ours]
    # `action` is empty in the measurement wherever `getActionCommand()` equalled the
    # label, which is AWT's fallback and five of the eight rows.
    assert [r["action"] for r in ref] == [
        "" if i.action_command is None else i.action_command for i in ours]
    assert [r["action"] for r in ref].count("") == 5
    assert [r["trailing"] for r in ref] == ["yes"] + [""] * 7
    assert [r["listener"] for r in ref] == ["ij"] * 8
    assert [r["kind"] for r in ref] == ["item"] * 8, "no separator on this surface"
    # No accelerator on any row: `WMenuItemPeer` suppresses the column in a popup
    # (JDK 6288578), measured rather than assumed.
    assert {r["accel"] for r in ref} == {""}
    # And every row is enabled, which is what makes a greyed-out row a finding.
    assert {r["enabled"] for r in ref} == {"yes"}


def test_the_measurement_says_every_row_names_a_command_and_where_else_it_lives():
    """`entry` and `at_path`, the two columns that make these eight leaves and no commands.

    `entry` is `Menus.getCommands().get(action)` — non-`NONE` on all eight, unlike the image
    popup's `Duplicate Image...`. `at_path` is where the same command is reachable from on
    the menu bar, and it is non-empty on all eight, which is the whole argument for counting
    the surface as eight *rows* rather than as eight new commands to build.
    """
    ref = _reference()
    assert [r for r in ref if r["entry"] in ("", "NONE")] == []
    assert [r for r in ref if not r["at_path"]] == []
    # The one that matters: the trailing space picks the *selection* dialog out of two.
    props = ref[0]
    assert props["action"] == "Properties... "
    assert props["at_path"] == "Edit > Selection > Properties... "


def test_a_selection_that_changed_only_its_height_is_not_unchanged():
    """`r2.height==r1.height` is a clause of its own (`:1260`), and a comparison that
    dropped it survived a mutation pass: every other case varied x, y or width."""
    assert ic.long_click_outcome(_rect(), _rect(h=17), False, 0) == (False, False)
    assert ic.long_click_outcome(_rect(), _rect(y=9), False, 0) == (False, False)


def test_a_two_point_selection_is_not_the_click_that_size2_le_1_means():
    """`size2<=1` (`:1264`) is *"a click, not a drag"*, so the boundary is at one vertex
    and not at two. A line has two, and a press that produced one where there was no
    selection before must be left alone rather than deleted."""
    line = _rect(type=ij1_roi.LINE, w=6, h=0)
    assert line.size() == 2
    assert ic.long_click_outcome(None, line, False, 0) == (False, False)
    point = _rect(type=ij1_roi.POINT, xs=(4,), ys=(4,))
    assert point.size() == 1
    assert ic.long_click_outcome(None, point, False, 0) == (True, True)


def test_empty_needs_both_dimensions_zero_and_not_either():
    """`r2.width==0 && r2.height==0` (`:1257`) — a box with one zero dimension is a drag
    along a line, which is a selection ij1 keeps. `and` mutated to `or` survived until
    this case existed."""
    assert ic.long_click_outcome(None, _rect(w=0, h=0), False, 0) == (True, True)
    # `contains` is false for either of these, so they cannot reach the popup by the other
    # route — which is what makes them a test of `empty` alone.
    assert ic.long_click_outcome(None, _rect(w=0, h=16), False, 0) == (False, False)
    assert ic.long_click_outcome(None, _rect(w=20, h=0), False, 0) == (False, False)
