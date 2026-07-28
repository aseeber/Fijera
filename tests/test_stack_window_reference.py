"""What Fiji's own stack window, icon and two dialogs look like.

The reference for milestone 2's chrome, from #36. A reference asset nobody diffs
against is not evidence — `toolbar-fiji-609x31.png` sat unused for a whole ticket
and the first session to compare against it found two bugs in ten minutes. So the
four TSVs and ten PNGs get a diff harness before anything is built against them.

Three tiers, failing differently on purpose:

- **Against the committed reference** (`docs/wayfinder/stackwin-*.tsv`) — what the
  team's Fiji put on screen, recorded once. Runs anywhere, needs no Fiji.
- **Against nothing at all** — the rules re-derived from the pixels and the
  arithmetic: which colour the triangle is, where the stroke's square cap reaches,
  how a small image widens the insets. This is the tier that catches what a
  reimplementation actually gets wrong.
- **Against PyFiji** — the one constant this reference exists to replace.

The one that matters most is `test_the_band_is_twenty_two_and_the_widget_says_sixteen`.
Every other test here would still pass with PyFiji's guess untouched, because
nothing in the suite has ever known what the band's height should be.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import stackwindow_survey as sw                                    # noqa: E402

GEO = sw.geometry()
DARK_GRAY = (64, 64, 64)          # java.awt.Color.darkGray
BLACK = (0, 0, 0)


def rgb(name: str) -> np.ndarray:
    """A committed PNG as an (h, w, 3) int array."""
    from PIL import Image
    return np.array(Image.open(sw._which(name)).convert("RGB")).astype(int)


def inked(a: np.ndarray) -> np.ndarray:
    """Where the icon is not white."""
    return (a != 255).any(axis=2)


# ---------------------------------------------------------------------------
# Against the committed reference
# ---------------------------------------------------------------------------

def test_the_band_is_one_selector_of_seventeen_plus_the_gap():
    """22, and every term of it is measured rather than chosen.

    17 is a native Win32 scrollbar's preferred height on this desktop — not a
    constant in any source file — and 5 is `ImageWindow.VGAP`.
    """
    assert sw.geo("real17", "sliderHeight field", GEO) == "22"
    assert sw.geo("real17", "zSelector preferredSize", GEO) == "80x17"
    assert sw.geo("real17", "zSelector bar preferredSize", GEO) == "50x17"
    assert sw.vgap(GEO) == 5
    assert sw.recomputed_band("real17", GEO) == 22


@pytest.mark.parametrize("case,selectors,band", [
    ("real17", 1, 22),
    ("small17", 1, 22),
    ("hyper234", 3, 66),
])
def test_the_band_is_a_sum_and_the_hyperstack_is_what_proves_it(case, selectors, band):
    """One selector cannot tell a sum from an assignment; three can.

    `addScrollbars` accumulates `preferredSize.height + VGAP` per selector
    (`StackWindow.java:76,89,102`) and pushes the total through
    `setSliderHeight`. Only a window with more than one selector distinguishes
    that from "the band is 22".
    """
    assert int(sw.geo(case, "selector count", GEO)) == selectors
    assert int(sw.geo(case, "sliderHeight field", GEO)) == band
    assert sw.recomputed_band(case, GEO) == band


@pytest.mark.parametrize("case", sw.CASES)
def test_the_frame_height_closes_with_no_residual(case):
    """insets + 2*VGAP + canvas + band, exactly — `ImageLayout` has no slack."""
    top, _, bottom, _ = sw.insets(sw.geo(case, "window insets", GEO))
    canvas_h = sw.bounds(sw.geo(case, "canvas bounds", GEO))[3]
    band = int(sw.geo(case, "sliderHeight field", GEO))
    frame_h = sw.bounds(sw.geo(case, "window bounds", GEO))[3]
    assert frame_h == top + bottom + 2 * sw.vgap(GEO) + canvas_h + band
    assert sw.geo(case, "frame height residual", GEO) == "0"


def test_the_selector_is_stretched_to_the_canvas_not_to_its_preferred_width():
    """80 preferred, 1434 on screen.

    `ImageLayout.layoutContainer` sets a `ScrollbarWithLabel`'s width to the
    canvas's preferred width, floored at the selector's own minimum of 80. So the
    preferred width is a *floor for a tiny image*, never the width used — and the
    minimum size (80x15) contributes its width but never its height, because
    `getPreferredSize` clamps only the width against it
    (`ScrollbarWithLabel.java:38-49`).
    """
    assert sw.geo("real17", "zSelector preferredSize", GEO) == "80x17"
    assert sw.geo("real17", "zSelector minimumSize", GEO) == "80x15"
    _, _, w, h = sw.bounds(sw.geo("real17", "zSelector bounds", GEO))
    canvas_w = sw.bounds(sw.geo("real17", "canvas bounds", GEO))[2]
    assert (w, h) == (canvas_w, 17)


def test_a_plain_stacks_selector_is_labelled_t_and_is_the_animation_selector():
    """`'t'`, not `'z'` — so the icon is a play-pause button and it is live.

    `nChannels>1||nFrames>1?'z':'t'` with both 1 (`StackWindow.java:84`), and
    `animationSelector = zSelector` on the same branch (`:87`). The letters only
    appear on a hyperstack, which is why the `'z'` and `'c'` assets here come from
    the synthetic control.
    """
    assert sw.geo("real17", "zSelector icon type char", GEO) == "'t'"
    assert sw.geo("icon", "animationSelector is zSelector", GEO) == "true"
    assert sw.geo("hyper234", "zSelector icon type char", GEO) == "'z'"
    assert sw.geo("hyper234", "cSelector icon type char", GEO) == "'c'"
    assert sw.geo("hyper234", "tSelector icon type char", GEO) == "'t'"


def test_the_icon_box_is_twelve_by_seventeen_and_the_paint_covers_twelve_by_fourteen():
    """The one geometry error the committed pixels would otherwise hide.

    `Icon.getPreferredSize` returns 12x14 and `paint` fills exactly that white
    (`ScrollbarWithLabel.java:164-174`), but `BorderLayout.WEST` stretches the
    Canvas to the panel's height, so the box on screen is 12x**17**. The three
    rows `paint` never touches show the component's *background* — which on this
    desktop is white, the same as the fill, so the difference is invisible. It
    stops being invisible under `Prefs.blackCanvas`, which this team does not set.
    """
    assert sw.geo("real17", "zSelector icon preferredSize", GEO) == "12x14"
    assert sw.bounds(sw.geo("real17", "zSelector icon bounds", GEO)) == (0, 0, 12, 17)
    assert sw.awt_color(sw.geo("real17", "zSelector icon background", GEO)) == (255, 255, 255)
    assert sw.geo("env", "Prefs.blackCanvas", GEO) == "false"

    paint = sw.png_argb(sw._which("playpause-fiji-12x14.png"))
    box = sw.png_argb(sw._which("playpause-box-fiji-12x17.png"))
    assert paint.shape == (14, 12) and box.shape == (17, 12)
    assert np.array_equal(box[:14], paint)
    assert (box[14:] == 0xFFFFFFFF).all()


def test_the_capture_and_the_widget_are_the_same_pixels():
    """Two kinds of reference pixel, each the other's witness.

    The band strip is a *platform* capture — the scrollbar in it is a native Win32
    control and no Java2D reproduces it — and its left 12x17 is the play-pause
    icon, whose pixels came straight out of the component. Identical means nothing
    occluded the window *and* the widget reference is what reaches the screen.
    """
    assert sw.geo("band", "icon widget vs screen", GEO).startswith("identical over 12x17")
    strip = sw.png_argb(sw._which(sw.geo("band", "png", GEO)))
    box = sw.png_argb(sw._which("playpause-box-fiji-12x17.png"))
    assert strip.shape == (17, 1434)
    assert np.array_equal(strip[:17, :12], box)


def test_the_greyed_band_is_actually_different():
    """ADR 0009 greys the sliders for a locked image and PyFiji already claims to.

    An asset that were pixel-identical to the enabled one would make the claim
    untestable, so the difference is asserted, and where it falls: the arrows and
    the thumb, not the track.
    """
    enabled = rgb(sw.geo("band", "png", GEO))
    disabled = rgb("stackband-disabled-fiji-1434x17.png")
    differing = (enabled != disabled).any(axis=2)
    assert differing.sum() > 500
    assert sw.geo("band disabled", "bar isEnabled", GEO) == "false"
    assert sw.geo("band disabled", "bar isEnabled restored", GEO) == "true"
    # The dark arrow glyphs lose ink; the track keeps its colour.
    dark_before = int((enabled.mean(axis=2) < 150).sum())
    dark_after = int((disabled.mean(axis=2) < 150).sum())
    assert dark_after < dark_before


def test_a_small_image_widens_the_insets_and_the_real_stack_is_not_small():
    """`getInsets` pads an image narrower than MIN_WIDTH, which changes the frame.

    `extraWidth = (MIN_WIDTH - width*mag)/2` (`ImageWindow.java:271`), so the
    64-px control gets 8+32=40 on each side while the 1434-px canvas gets 8. A
    PyFiji that hardcodes one of the two is wrong for the other.
    """
    assert sw.insets(sw.geo("small17", "window insets", GEO)) == (42, 40, 8, 40)
    assert sw.insets(sw.geo("small17", "window insets(false)", GEO)) == (42, 8, 8, 8)
    assert sw.insets(sw.geo("real17", "window insets", GEO)) == (42, 8, 8, 8)

    min_width = int(sw.geo("env", "ImageWindow.MIN_WIDTH", GEO))
    extra = int((min_width - 64 * 1.0) / 2.0)
    assert extra == 32 and 8 + extra == 40


def test_the_subtitle_gains_the_slice_counter_and_loses_the_label():
    """`1/17; 4302x2862 pixels; 16-bit; 399MB` — and no `(label)` term.

    A stack's subtitle prefixes the position, and adds the slice label in
    parentheses when there is one. The real import has none, which is the same
    finding #35 recorded from the other end: `FolderOpener` passes each file's
    title as the label and it does not survive to `getSliceLabel`. The synthetic
    control, whose slices were named, shows the term the real one lacks.
    """
    assert sw.geo("real17", "subtitle", GEO) == "1/17; 4302x2862 pixels; 16-bit; 399MB"
    assert sw.geo("small17", "subtitle", GEO) == "1/17 (s1); 64x64 pixels; 16-bit; 136K"
    assert sw.geo("hyper234", "subtitle", GEO).startswith("c:1/2 z:1/3 t:1/4 (h1);")
    assert "(" not in sw.geo("real17", "subtitle", GEO)


def test_the_window_title_carries_the_zoom():
    assert sw.geo("real17", "window title", GEO).endswith(" (33.3%)")
    assert sw.geo("real17", "canvas magnification", GEO).startswith("0.333")
    assert sw.geo("small17", "window title", GEO) == "small17"


# ---------------------------------------------------------------------------
# The two dialogs
# ---------------------------------------------------------------------------

def test_the_zprojection_dialog_opens_on_max_because_of_the_preference():
    """ADR 0011's first behaviour key, seen on screen rather than argued.

    `.zproject.method=1` is the team's value, and index 1 of the six is Max
    Intensity. A PyFiji reading no preferences would offer Average.
    """
    assert sw.geo("env", "Prefs.get zproject.method", GEO) == "1"
    assert sw.geo("zprojection", "choice 0 selected", GEO) == "1 = Max Intensity of 6"


def test_the_zprojection_dialog_is_nine_components_from_three_add_calls():
    """Three `add*` calls, nine components: each one makes a Label *and* a field.

    The ticket called it "three widgets in two kinds", which is the call count.
    What has to be laid out is 3 Labels, 2 TextFields, 1 Choice, and a Panel
    holding the two Buttons — and the Start/Stop fields carry the stack's real
    bounds, not 1 and 1.
    """
    rows = sw.dialog("zprojection")
    assert len(rows) == 9
    by_class = {}
    for r in rows:
        by_class[r["class"].split(".")[-1]] = by_class.get(r["class"].split(".")[-1], 0) + 1
    assert by_class == {"Label": 3, "TextField": 2, "Choice": 1, "Panel": 1, "Button": 2}
    text = [r["text"] for r in rows]
    assert "1" in text and "17" in text                 # start slice, stop slice
    assert "<  OK  >" in text and "<Cancel>" in text     # OK keeps its four spaces


def test_the_import_dialog_carries_a_class_that_is_not_awts():
    """`ij.gui.TrimmedButton` is the Browse button, and it is ij1's own.

    Seven classes, one of which no AWT reimplementation gets for free. The Dir row
    is a Panel with a 444-px TextField and a 56-px TrimmedButton, laid out
    FlowLayout(LEFT, 0, 0) — so the field and its button are one grid cell.
    """
    rows = sw.dialog("importsequence")
    assert len(rows) == 27
    classes = {r["class"] for r in rows}
    assert "ij.gui.TrimmedButton" in classes
    assert len({c.split(".")[-1] for c in classes}) == 7
    dir_panel = [r for r in rows if r["idx"] == "1"][0]
    assert dir_panel["layout"] == "FlowLayout align=0 hgap=0 vgap=0"
    kids = [r for r in rows if r["parent"] == "row1"]
    assert [int(r["w"]) for r in kids] == [444, 56]


def test_the_import_dialogs_count_field_reads_three_dashes():
    """`---`, because the directory the preference points at is gone.

    `showDialog` lists the remembered directory to fill Count and falls back to
    `"---"` when `File.list()` returns null (`FolderOpener.java:570-575`).
    `Tools.parseDouble("---")` is NaN, so `nFiles` stays the whole list — the
    quirk #35 read out of the source, here on screen, with the reason beside it.
    """
    rows = sw.dialog("importsequence")
    count = [r for r in rows if r["idx"] == "13"][0]
    assert count["text"] == "---"
    dir_field = [r for r in rows if r["idx"] == "2"][0]
    assert "exists=false" in dir_field["text"]
    assert dir_field["text"].startswith("<path, redacted")


def test_the_two_hint_labels_are_the_only_ones_not_in_the_dialogs_font():
    """`IJ.font10` for the two `addMessage` hints, the frame's font for the rest.

    `GenericDialog` takes its font from the ImageJ frame (`:108`), which is
    Dialog 12 here; `FolderOpener` passes `IJ.font10` for its two grey hints
    (`:580,585`). They are also the only rows that fill horizontally.
    """
    rows = sw.dialog("importsequence")
    small = [r for r in rows if r["font"] == "SansSerif 10 style=0"]
    assert [r["text"] for r in small] == ["drag and drop target", "enclose regex in parens"]
    assert all("fill=2" in r["gbc"] for r in small)
    assert all(r["font"] == "Dialog 12 style=0"
               for r in rows if r["font"] and r not in small)


def test_the_three_checkboxes_and_the_one_that_is_ticked():
    """Sort on, virtual off, separate images off — the dialog a teammate sees.

    #35 measured the macro-mode counterpart: a checkbox read from an options
    string is true only if its key is present, so the same import driven by macro
    silently sorts differently from this.
    """
    rows = sw.dialog("importsequence")
    boxes = [r["text"] for r in rows if r["class"].endswith("Checkbox")]
    assert boxes == ["Sort names numerically state=true",
                     "Use virtual stack state=false",
                     "Open as separate images state=false"]


def test_only_the_import_dialog_has_a_help_button():
    """`addHelp` is FolderOpener's, not ZProjector's, and it lands in the button row."""
    zproj = [r["text"] for r in sw.dialog("zprojection") if r["class"].endswith("Button")]
    imp = [r["text"] for r in sw.dialog("importsequence")
           if r["class"].endswith("Button") or r["class"].endswith("TrimmedButton")]
    assert zproj == ["<  OK  >", "<Cancel>"]
    assert imp == ["<Browse>", "<  OK  >", "<Cancel>", "<Help>"]


def test_both_dialogs_are_modal_resizable_and_windows_decorated():
    """The client area is the comparable number; the frame around it is Windows'."""
    for name, client in (("zprojection", "226x128"), ("importsequence", "550x376")):
        assert sw.geo(name, "dialog modal", GEO) == "true"
        assert sw.geo(name, "dialog resizable", GEO) == "true"
        assert sw.insets(sw.geo(name, "dialog insets", GEO)) == (41, 18, 18, 18)
        assert sw.geo(name, "client size", GEO) == client
        # SystemColor.control, so the background is Windows' choice and not ij1's.
        assert sw.awt_color(sw.geo(name, "dialog background", GEO)) is None


# ---------------------------------------------------------------------------
# Image > Stacks, live
# ---------------------------------------------------------------------------

def test_the_stacks_menu_is_nineteen_ij1_rows_and_eight_of_fijis():
    """27 on screen where `IJ_Props.txt` has 17.

    The subtraction: 17 from `stacks01`-`stacks17`, then two submenus ij1 creates
    in code (`Menus.java:177-178`), then a separator and seven entries Fiji
    installs. ADR 0005 makes Fiji's window the target, so 27 is the number, and
    the same shape already bit once — the two `Plugins > Utilities` menus.
    """
    rows = sw.menu()
    assert len(rows) == 27
    props = [r for r in rows if r["props_value"]]
    assert len(props) == 17
    assert [r["idx"] for r in props] == [str(i) for i in range(1, 18)]
    code = [r["label"] for r in rows if not r["props_value"]
            and r["label"] in sw.IJ1_CODE_ROWS]
    assert code == ["Animation ", "Tools "]
    fijis = [r["label"] for r in rows if not r["props_value"]
             and r["label"] not in sw.IJ1_CODE_ROWS]
    assert fijis == ["-", "Radial Reslice", "Dynamic Reslice", "Series Labeler",
                     "Kalman Stack Filter", "Time Stamper", "Reslice Z", "View5D"]


def test_z_project_is_the_twelfth_row_and_carries_no_menu_shortcut():
    """`stacks12`, and its `u` hotkey is not an AWT MenuShortcut.

    ADR 0011 parses the four hand-bound `plugin00` shortcuts, of which `Z
    Project...` has `u`; nothing in the menu shows it, because ij1 dispatches
    those itself rather than through AWT.
    """
    row = [r for r in sw.menu() if r["idx"] == "12"][0]
    assert row["label"] == "Z Project..."
    assert row["props_value"] == '"Z Project...",ij.plugin.ZProjector'
    assert row["shortcut"] == ""


def test_one_bracket_becomes_a_shortcut_and_two_stay_in_the_label():
    """`Orthogonal Views[H]` loses its bracket and gains Ctrl+Shift+H; `[>]` and
    `[/]` keep theirs and get nothing.

    All three rows carry the bracket grammar in `IJ_Props.txt` and the menu
    treats them differently, so a PyFiji that strips brackets uniformly renders
    two labels wrong — and one that never strips renders the third wrong.
    """
    rows = {r["idx"]: r for r in sw.menu()}
    assert rows["11"]["props_value"].startswith('"Orthogonal Views[H]"')
    assert rows["11"]["label"] == "Orthogonal Views"
    assert rows["11"]["shortcut"] == "Ctrl+Shift+H"
    for idx, label in (("3", "Next Slice [>]"), ("10", "Reslice [/]...")):
        assert rows[idx]["label"] == label
        assert rows[idx]["shortcut"] == ""


# ---------------------------------------------------------------------------
# Against nothing at all — the rules, re-derived from the pixels
# ---------------------------------------------------------------------------

def test_the_idle_triangle_is_dark_gray_and_contains_no_black():
    """`Color.darkGray`, which is (64,64,64) and not black.

    The animating branch *is* black (`ScrollbarWithLabel.java:194,202`), so the
    two branches are told apart by their darkest pixel. A reimplementation
    reaching for black draws an icon that is right in shape and wrong in weight,
    which no shape assertion catches.
    """
    idle = rgb("playpause-fiji-12x14.png")
    solid = idle.reshape(-1, 3)
    assert tuple(idle[7, 5]) == DARK_GRAY
    assert not (solid == BLACK).all(axis=1).any()
    assert (solid == DARK_GRAY).all(axis=1).sum() == 24

    animating = rgb("playpause-animating-fiji-12x14.png").reshape(-1, 3)
    assert (animating == BLACK).all(axis=1).sum() == 18


def test_the_triangle_has_a_flat_left_edge_at_x_equals_three():
    """`GeneralPath` (3,2) -> (10,7) -> (3,12), filled.

    Two properties pin it without hardcoding 46 pixels: every inked row starts at
    x=3, and the widest row is the tip's, y=7. An off-by-one in either coordinate
    breaks one of them.
    """
    ink = inked(rgb("playpause-fiji-12x14.png"))
    rows_with_ink = [y for y in range(ink.shape[0]) if ink[y].any()]
    assert rows_with_ink == list(range(2, 12))
    for y in rows_with_ink:
        assert np.flatnonzero(ink[y])[0] == 3, f"row {y} does not start at x=3"
    widths = {y: int(ink[y].sum()) for y in rows_with_ink}
    assert max(widths, key=widths.get) in (6, 7)
    assert sw.geo("icon idle", "ink extent", GEO) == "3,2 to 9,11"


def test_the_animating_bars_reach_one_row_beyond_the_line_they_are_drawn_from():
    """`new BasicStroke(2)` defaults to CAP_SQUARE, which is a whole pixel each end.

    `drawLine(3,3,3,11)` with a butt cap would ink rows 3..11; the square cap
    extends it to 2..12, and that is what the pixels show. Two bars, at x=3 and
    x=8, each with the half-covered column either side that antialiasing gives a
    2-wide line centred on an integer.
    """
    ink = inked(rgb("playpause-animating-fiji-12x14.png"))
    rows_with_ink = [y for y in range(ink.shape[0]) if ink[y].any()]
    assert rows_with_ink == list(range(2, 13))
    columns = sorted(np.flatnonzero(ink.any(axis=0)).tolist())
    assert columns == [2, 3, 4, 7, 8, 9]
    core = rgb("playpause-animating-fiji-12x14.png")
    assert tuple(core[7, 3]) == BLACK and tuple(core[7, 8]) == BLACK
    assert tuple(core[7, 2]) != BLACK and tuple(core[7, 4]) != BLACK


def test_the_letter_branch_is_the_other_icon_and_it_is_black():
    """`drawLetter` puts `ImageJ.SansSerif14` at (2,12) in plain black.

    Fog for this map — the letters only appear on a hyperstack — but the same
    Canvas, so the asset costs nothing and the branch is on the record.
    """
    z = rgb("sliderletter-z-fiji-12x14.png")
    assert (z.reshape(-1, 3) == BLACK).all(axis=1).any()
    ink = inked(z)
    assert [y for y in range(ink.shape[0]) if ink[y].any()] == list(range(4, 12))
    assert sw.geo("icon letter", "ink extent", GEO) == "2,4 to 7,11"
    assert sw.geo("icon letter c", "ink extent", GEO) == "3,4 to 7,11"


def test_a_submenu_name_with_an_underscore_becomes_one_with_a_trailing_space():
    """Which is why two rows of the live menu end in a space.

    `Menus.java:177-178` asks for `Image>Stacks>Animation_`; `:522-523` replaces
    `_` with a space when the name has none of its own. So the label is
    `"Animation "` and a PyFiji that trims it renders a different menu.
    """
    labels = [r["label"] for r in sw.menu() if r["label"] in sw.IJ1_CODE_ROWS]
    assert labels == ["Animation ", "Tools "]
    for label in labels:
        assert label.endswith(" ") and label.strip() == label[:-1]


def test_the_guiscale_is_one_so_every_number_here_is_the_unscaled_one():
    """The icon's whole geometry is `(int)(12*SCALE)` and `(int)(14*SCALE)`.

    `Prefs.getGuiScale()` is read once into a `private final double` at
    construction (`ScrollbarWithLabel.java:149`), so a machine with a different
    scale gets a different icon and a different band. Every dimension in this
    file is this desktop's, and the reference says so out loud.
    """
    assert sw.geo("env", "Prefs.getGuiScale", GEO) == "1"
    assert sw.geo("icon", "SCALE field", GEO) == "1"
    assert sw.geo("icon", "stroke", GEO) == "2"
    assert sw.geo("real17", "TEXT_GAP field", GEO) == "11"


# ---------------------------------------------------------------------------
# Against PyFiji
# ---------------------------------------------------------------------------

#: The three measured cases, as (case, canvas, selector heights, band, frame height).
#: `hyper234` is the control that turns `setSliderHeight`'s arithmetic into evidence:
#: one selector cannot tell a sum from an assignment.
BAND_CASES = [("real17", 954, [17], 22, 1036),
              ("small17", 64, [17], 22, 146),
              ("hyper234", 64, [17, 17, 17], 66, 190)]


@pytest.mark.parametrize("case,canvas_h,heights,band,frame_h", BAND_CASES)
def test_pyfijis_band_arithmetic_reproduces_every_measured_case(
        case, canvas_h, heights, band, frame_h):
    """The gap this reference existed to close, now closed — and asserted as a *sum*.

    `pyfiji.ui.image_window.SCROLLBAR_HEIGHT = 16` used to be the whole band: a
    guess its own comment admitted to, with no icon and no VGAP. #38 replaced it with
    `ij1.image_window.slider_height`, so this test compares PyFiji's arithmetic
    against all three measured cases at once. The **hyperstack** row is what fails if
    someone reintroduces a constant: 22 is reachable by assignment, 66 is not.

    The frame height is checked in *client* coordinates, since PyFiji's window is
    frameless — the decoration's 31 px top and 8 px bottom are Windows', which is why
    the reference's own `insets` row carries them and this does not.
    """
    from pyfiji.ij1 import image_window as ij1_window

    assert sw.geo(case, "sliderHeight field", GEO) == str(band)
    assert ij1_window.slider_height(heights) == band
    top, _, bottom, _ = sw.insets(sw.geo(case, "window insets", GEO))
    decoration_top = top - ij1_window.TEXT_GAP
    decoration_bottom = bottom
    client_h = frame_h - decoration_top - decoration_bottom
    assert ij1_window.window_height(canvas_h, band) == client_h


@pytest.mark.parametrize("case,canvas_h,heights,band,frame_h", BAND_CASES)
def test_pyfiji_leaves_ij1s_gap_between_the_canvas_and_the_first_selector(
        case, canvas_h, heights, band, frame_h):
    """The bug the scaffolding had: the bar was flush against the canvas.

    `ImageLayout.moveComponents` advances `y += vgap + d.height` *before* placing each
    component after the canvas (`ImageLayout.java:68`), so there is a VGAP between the
    image and the first selector and between every pair after it. The old widget
    placed its scrollbar at `TEXT_GAP + VGAP + canvas_h` — five pixels high.

    Checked against the measured selector origins rather than against the formula, by
    subtracting the decoration the reference's frame coordinates include.
    """
    from pyfiji.ij1 import image_window as ij1_window

    top = sw.insets(sw.geo(case, "window insets", GEO))[0] - ij1_window.TEXT_GAP
    # `geo` asserts the row exists, and `real17` has no cSelector at all — so read the
    # table directly here rather than asking for a row that is legitimately absent.
    measured = [sw.bounds(GEO[(case, f"{n} bounds")])[1] - top
                for n in ("cSelector", "zSelector", "tSelector")
                if (case, f"{n} bounds") in GEO]
    assert measured == ij1_window.selector_origins(canvas_h, heights)
    # And the first one really is a VGAP below the canvas, not flush with it.
    canvas_bottom = ij1_window.TEXT_GAP + ij1_window.VGAP + canvas_h
    assert measured[0] - canvas_bottom == ij1_window.VGAP == 5


def test_pyfiji_labels_a_plain_stacks_selector_t_and_a_hyperstacks_z():
    """The rule the ticket asked to be asserted rather than assumed.

    A test that pinned `'z'` would be pinning a reading of the intent; the code says
    `nChannels>1||nFrames>1?'z':'t'` and the measurement says `'t'`. That `'t'` is
    what makes the icon a play-pause button instead of a letter, so the whole reason
    this map draws a live control rests on it.
    """
    from pyfiji.ij1 import image_window as ij1_window

    assert sw.geo("real17", "zSelector icon type char", GEO) == "'t'"
    assert ij1_window.selector_label(1, 17, 1) == "t"
    for name, nc, nz, nt in (("cSelector", 2, 3, 4), ("zSelector", 2, 3, 4),
                             ("tSelector", 2, 3, 4)):
        measured = sw.geo("hyper234", f"{name} icon type char", GEO).strip("'")
        if name == "zSelector":
            assert ij1_window.selector_label(nc, nz, nt) == measured == "z"
        else:
            assert measured == name[0]


def test_pyfijis_block_increment_and_width_floor_match_the_measured_bars():
    """`nSlices/10` floored at 1, and the 80-px width that is only ever a floor."""
    from pyfiji.ij1 import image_window as ij1_window

    for case, n in (("real17", 17), ("small17", 17)):
        rng = sw.geo(case, "zSelector bar range", GEO)
        assert f"block={ij1_window.block_increment(n)}" in rng
    assert ij1_window.block_increment(17) == 1        # the milestone's own stack
    assert ij1_window.block_increment(100) == 10      # where it stops being 1
    # 1434 on the real canvas, 80 on a 64-px one — wider than the image it belongs to.
    assert ij1_window.selector_width(1434) == \
        int(sw.bounds(sw.geo("real17", "zSelector bounds", GEO))[2]) == 1434
    assert ij1_window.selector_width(64) == \
        int(sw.bounds(sw.geo("small17", "zSelector bounds", GEO))[2]) == 80


def _rendered_icon(app, type_char, animating, h):
    """PyFiji's icon into an `h`-tall box, pre-filled with the window background.

    The pre-fill is the AWT peer's clear, which is what makes the box 12x17 while
    `paint` covers 12x14 — so rendering at h=17 reproduces the screen's box and
    h=14 reproduces what `paint` alone produces. Same two sizes #36 committed.
    """
    from PySide6.QtGui import QImage, QPainter

    from pyfiji.ij1 import image_window as ij1_window
    from pyfiji.ui.painter import QtPainter

    img = QImage(ij1_window.ICON_WIDTH, h, QImage.Format_RGB32)
    img.fill(0xFF000000 | (ij1_window.IMAGE_WINDOW_BG[0] << 16)
             | (ij1_window.IMAGE_WINDOW_BG[1] << 8) | ij1_window.IMAGE_WINDOW_BG[2])
    qp = QPainter(img)
    ij1_window.draw_slider_icon(QtPainter(qp), type_char, animating)
    qp.end()
    a = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(h, img.width(), 4)
    return a[..., 2::-1].astype(int)               # BGRA -> RGB


def _extent(a):
    ys, xs = np.nonzero(inked(a))
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


#: The play-pause icon, both branches and both sizes, with the residual #38 measured.
#: `differing`/`max_delta` are **pinned numbers, not tolerances** — the solid pixels
#: and the extent are asserted exactly, and these say how much antialiasing fringe is
#: left over so a regression has to move them. Fourteen and twenty-two pixels of a
#: 168-pixel tile, none of them off by more than 2 of 255.
ICON_CASES = [
    ("playpause-fiji-12x14.png", False, 14, 46, 24, (3, 2, 9, 11), 14, 2),
    ("playpause-box-fiji-12x17.png", False, 17, 46, 24, (3, 2, 9, 11), 14, 2),
    ("playpause-animating-fiji-12x14.png", True, 14, 66, 18, (2, 2, 9, 12), 22, 1),
    ("playpause-animating-box-fiji-12x17.png", True, 17, 66, 18, (2, 2, 9, 12), 22, 1),
]


@pytest.mark.parametrize("png,animating,h,nonwhite,solid,extent,differing,max_delta",
                         ICON_CASES)
def test_pyfijis_play_pause_icon_is_fijis_on_every_solid_pixel(
        app, png, animating, h, nonwhite, solid, extent, differing, max_delta):
    """The one asset in this reference that is a real diff target.

    The icon is Java2D into a component, so anything drawing the same path with the
    same antialiasing can reproduce it — unlike the dialogs, whose widgets are native
    Win32 controls. Asserted exactly on what must match exactly, in #14's sense:
    **every solid pixel, the ink extent, and the non-white count**. The remainder is
    antialiasing fringe, pinned rather than tolerated.

    Both branches, because they are told apart by colour and not by shape, and both
    sizes, because the 12x17 box is three rows of *background* the paint never
    touches — `CONTEXT.md`'s nineteenth caution.
    """
    ours = _rendered_icon(app, "t", animating, h)
    ref = rgb(png)
    solid_colour = np.array(BLACK if animating else DARK_GRAY)
    assert ours.shape == ref.shape
    assert int(inked(ours).sum()) == int(inked(ref).sum()) == nonwhite
    assert _extent(ours) == _extent(ref) == extent
    ours_solid = (ours == solid_colour).all(axis=2)
    ref_solid = (ref == solid_colour).all(axis=2)
    assert int(ref_solid.sum()) == solid
    assert (ours_solid == ref_solid).all(), "a solid pixel moved"
    d = np.abs(ours - ref).max(axis=2)
    assert (int((d > 0).sum()), int(d.max())) == (differing, max_delta)


def test_the_stroke_normalisation_is_what_makes_the_bars_match(app):
    """Not a spare assertion: without it the animating icon is 48 pixels wrong.

    Java2D's default `STROKE_NORMALIZE` centres a stroke on pixel centres, so a
    2-wide line at x=3 covers x 2.5 to 4.5 — half of column 2, all of 3, half of 4 —
    and the square cap stretches y from 2.5 to 12.5. Drawn on raw integer coordinates
    Qt gives two *solid* columns and one row less: 40 non-white where Fiji has 66, and
    the extent short by a row. `ui/painter.QtPainter._stroke` is where the +0.5 lives,
    and this test is why it must stay applied to a 2-wide pen and not only a 1-wide one.
    """
    from PySide6.QtGui import QImage, QPainter, QPen
    from PySide6.QtCore import Qt

    from pyfiji.ij1 import image_window as ij1_window

    img = QImage(ij1_window.ICON_WIDTH, 14, QImage.Format_RGB32)
    img.fill(0xFFFFFFFF)
    qp = QPainter(img)
    qp.setRenderHint(QPainter.Antialiasing, True)
    qp.setPen(QPen(Qt.black, ij1_window.ICON_BAR_STROKE, Qt.SolidLine,
                   Qt.SquareCap, Qt.MiterJoin))
    for x in ij1_window.ICON_BAR_X:                  # no +0.5 — the wrong way
        qp.drawLine(x, ij1_window.ICON_BAR_Y[0], x, ij1_window.ICON_BAR_Y[1])
    qp.end()
    a = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(
        14, img.width(), 4)[..., 2::-1].astype(int)
    ref = rgb("playpause-animating-fiji-12x14.png")
    assert int(inked(a).sum()) == 40 and int(inked(ref).sum()) == 66
    assert _extent(a) == (2, 2, 8, 11) and _extent(ref) == (2, 2, 9, 12)
    assert int((np.abs(a - ref).max(axis=2) > 0).sum()) == 48
    # And the normalised path, for contrast, is the 22 the case above pins.
    ours = _rendered_icon(app, "t", True, 14)
    assert int((np.abs(ours - ref).max(axis=2) > 0).sum()) == 22


#: The letter branch, which does **not** match, with the residual measured. Fields are
#: (png, char, ref non-white, ours non-white, ref extent, ours extent, differing, max).
LETTER_CASES = [("sliderletter-z-fiji-12x14.png", "z", 28, 32,
                 (2, 4, 7, 11), (1, 4, 8, 11), 23, 219),
                ("sliderletter-c-fiji-12x14.png", "c", 28, 33,
                 (3, 4, 7, 11), (2, 4, 7, 11), 34, 198)]


@pytest.mark.parametrize("png,char,ref_nonwhite,our_nonwhite,ref_extent,our_extent,"
                         "differing,max_delta", LETTER_CASES)
def test_the_slider_letters_do_not_match_and_this_is_by_how_much(
        app, png, char, ref_nonwhite, our_nonwhite, ref_extent, our_extent,
        differing, max_delta):
    """A recorded divergence, not a passing comparison — read the name.

    The letters are **glyph rasterisation**, not geometry: `drawLetter` is a
    `drawString` in `ImageJ.SansSerif14`, and Qt's glyph rasteriser is not Java2D's.
    That subject has its own reference and its own tests
    (`tests/test_text_vs_java2d.py`, ADR 0003); nothing here can settle it, and a test
    that quietly loosened its tolerance until this passed would hide it.

    So the residual is pinned instead. It is allowed to be large — Fiji's `c` has no
    fully-black pixel at all and PyFiji's has two — and it is *not* allowed to change
    silently. The letters are also this map's **fog**: a plain stack's selector is
    labelled `'t'`, so nothing this milestone opens draws one.
    """
    ours = _rendered_icon(app, char, False, 14)
    ref = rgb(png)
    assert int(inked(ref).sum()) == ref_nonwhite
    assert int(inked(ours).sum()) == our_nonwhite
    assert _extent(ref) == ref_extent
    assert _extent(ours) == our_extent
    d = np.abs(ours - ref).max(axis=2)
    assert (int((d > 0).sum()), int(d.max())) == (differing, max_delta)
    assert (ours != ref).any(), "if this ever matches, replace the test with a match"


def test_pyfiji_shares_ij1s_gaps_but_not_its_band():
    """The gaps were already right; the band and the icon were never measured.

    `pyfiji.ij1.image_window` carries HGAP, VGAP and TEXT_GAP from ij1 and they
    agree with the reference — which is what makes the band's 16 the single
    outlier rather than one guess among four.
    """
    pytest.importorskip("PySide6")
    from pyfiji.ij1 import image_window as ij1_window

    assert ij1_window.VGAP == sw.vgap(GEO)
    assert ij1_window.HGAP == int(sw.geo("env", "ImageWindow.HGAP", GEO))
    assert ij1_window.TEXT_GAP == int(sw.geo("real17", "TEXT_GAP field", GEO))
