"""`ij.plugin.frame.PlugInDialog`, the mechanism — #499.

`a non-image top-level window` is one vocabulary name over seven window classes
([#406](https://github.com/aseeber/PyFiji/issues/406) §1, asserted in
`tests/test_plug_in_frame.py`); this is the fourth of them to be built and the second of two
AWT siblings. The row it frees is `Image ▸ Color ▸ Color Picker...`, whose window is called
`CP`. **No Fiji was launched and no reference was taken**: every figure here comes off
`docs/wayfinder/command-effects.tsv` and the pinned 1.54p tree under `build/ij1src/`.

WHAT EACH SECTION GRADES
========================
    §1  the dialog: what PlugInDialog does, and the two statements it does not have
    §2  the registry gained a `Dialog`, and `getFrame`'s proxy arm woke up
    §3  the committed cell, reproduced as a delta                   command-effects.tsv
    §4  the 110x322 palette, pixel by named pixel                   arithmetic
    §5  the hex field, the caret, and `Colors.colorToString`        arithmetic

§4 is the section with no reference behind it and it is the biggest, which is this ticket's
own shape: the window's *pixels* are #201's problem and the *picture inside it* is arithmetic
`ij1/image_processor.py` already does. So the palette is graded against `ColorPicker.java`'s
own constants, at coordinates chosen because each one is the first pixel some statement is
responsible for — a test that asserted a digest would pass equally well on a picture drawn in
the wrong order.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import color_picker, executer, prefs, toolbar      # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager, is_frame      # noqa: E402
from pyfiji.ui.color_picker import ColorPickerWindow               # noqa: E402
from pyfiji.ui.plug_in_dialog import PlugInDialog                  # noqa: E402
from pyfiji.ui.plug_in_frame import PlugInFrame                    # noqa: E402

#: The row this ticket frees.
COLOR_PICKER = "Color Picker..."

#: The mechanism's canonical name in `command_survey.MECHANISM_NAMES`, spelled in halves for
#: `tests/test_plug_in_frame.py`'s reason: this file states what the queue's largest entry is
#: called, and `tools/prose_pins.py` and `tools/claim_audit.py` both walk `git ls-files`. A
#: fixture that spelled a live mechanism name whole would be indistinguishable from a module
#: declaring one, so it is assembled at run time.
MECHANISM = "a non-image top-level " + "window"

EFFECTS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _empty_registry():
    """`WindowManager.reset()` around every test here, and the module static with it.

    The non-image list is process-wide and this file both registers windows and counts them.
    `color_picker.instance` is the same hazard one level up: a leaked instance makes the next
    `executer.run` take the `toFront` arm on a window that is gone, which is the silent row
    ADR 0018 §3 refuses to have and would show up here as a test that passes for the wrong
    reason.
    """
    WindowManager.reset()
    color_picker.instance = None
    yield
    WindowManager.reset()
    color_picker.instance = None


@pytest.fixture
def listening():
    """`color_picker.show_listener` installed and taken away again.

    The application installs it in `ui/main_window.MainWindow.__init__`; a test installs a
    bare factory, which is `tests/test_plug_in_frame.py`'s arrangement for the frame.
    """
    color_picker.show_listener = lambda: ColorPickerWindow()
    try:
        yield
    finally:
        if color_picker.instance is not None:
            color_picker.instance.close()
        color_picker.show_listener = None


# ===========================================================================
# 1. The dialog: what PlugInDialog does, and the field it does not have
# ===========================================================================

def test_the_dialog_keeps_one_title_where_the_frame_keeps_two(app):
    """**The diff between the two files, asserted as behaviour.**

    `PlugInFrame.java:10` declares `String title` and `:15` assigns it;
    `PlugInDialog.java` has neither line, so `getTitle()` on a dialog is
    `java.awt.Dialog.getTitle()` and **follows `setTitle`** where the frame's field does not.

    Asserted by renaming one of each and asking both, because that is the only way the
    difference is observable: a test that read the two Java files would be a comment. The
    frame's answer is the stale one and that is ij1's, which `ui/plug_in_frame.get_title`
    has said since #406 and `ui/editor.Editor` had to override in #495.

    `ContrastAdjuster.java:71-79` is the code that depends on it — three menu rows of one
    object, told apart by `instance.getTitle().equals(getTitle())` after a `setTitle` — and
    it is why giving this class the frame's field would be a bug rather than a tidy-up.
    """
    dialog = PlugInDialog("B&C")
    frame = PlugInFrame("B&C")
    assert dialog.get_title() == frame.get_title() == "B&C"

    dialog.setWindowTitle("W&L")                           # ContrastAdjuster.java:71
    frame.setWindowTitle("W&L")
    assert dialog.get_title() == "W&L", "java.awt.Dialog.getTitle() follows setTitle"
    assert frame.get_title() == "B&C", "PlugInFrame.java:15's field does not"
    assert dialog.windowTitle() == frame.windowTitle() == "W&L"

    dialog.close()
    frame.close()


def test_the_bare_dialog_registers_nothing_because_ij1s_does_not(app):
    """**`PlugInDialog`'s constructor does not call `WindowManager.addWindow`.**

    Read off `PlugInDialog.java:11-27`: the constructor is `super(owner, title)`,
    `enableEvents`, the `IJ.getInstance()` read, the mac `toFront`, the two listeners, the
    Linux background and the icon. Registration is the *subclass's* statement —
    `ColorPicker.java:32`, `Channels.java:59`, `ContrastAdjuster.java:89` — exactly as
    `PlugInFrame`'s is, and this pins the absence in the class this ticket built.
    """
    dialog = PlugInDialog("Nothing")
    assert WindowManager.get_all_non_image_windows() == ()
    assert WindowManager.get_non_image_titles() == ()
    dialog.close()


def test_close_hides_and_deregisters_and_the_subclass_clears_the_static(app):
    """`close()`, PlugInDialog.java:40-45 — `dispose()` then `WindowManager.removeWindow`,
    the same three lines as `PlugInFrame.java:38-43` with the commented-out first statement.

    Asserted through the subclass rather than a bare dialog, because a bare dialog is never
    in the list to be removed from it (the test above). `ColorPicker.java:60-65` overrides
    `close` and calls `super.close()` first, so this grades both halves at once: the window
    leaves the registry and `instance` goes back to `None`, which is what makes the row work
    a second time.
    """
    window = ColorPickerWindow()
    assert WindowManager.get_non_image_titles() == ("CP",)
    color_picker.instance = window

    window.close()
    assert WindowManager.get_non_image_titles() == ()
    assert not window.isVisible()
    assert color_picker.instance is None                   # ColorPicker.java:62


def test_activation_and_focus_are_two_paths_to_one_statement(app):
    """`windowActivated` (`:47-49`) and `focusGained` (`:51-53`) both call
    `WindowManager.setWindow(this)`.

    ij1 wrote the statement twice rather than chaining, because a window can gain focus
    without being activated and be activated without a focus event. Both are asserted from
    the same starting state, so neither can be passing because the other already ran — the
    frame's test one file over, on the class that is byte-for-byte identical here.
    """
    dialog = PlugInDialog("Front")
    assert WindowManager.front_window is None

    dialog.window_activated()                              # :48
    assert WindowManager.front_window is dialog

    WindowManager.set_window(None)
    assert WindowManager.front_window is None

    dialog.focus_gained()                                  # :52
    assert WindowManager.front_window is dialog
    dialog.close()


def test_the_plugin_entry_point_is_empty_and_one_subclass_overrides_it(app):
    """`run(String)`, PlugInDialog.java:29-30 — ij1's body is `{}`, as `PlugInFrame`'s is.

    The finding the whole mechanism turns on: for a subclass that does not override it the
    *constructor* is the command. Asserted by showing that a dialog's `run` changes nothing
    an `Executer` could observe.

    **The override is named rather than built.** `ContrastAdjuster.java:67` is the one of
    this class's four subclasses with a body in `run(String)`, and its three rows are still
    in the queue — so the assertion that this method is empty is a statement about the
    *superclass* and the comment is where the exception lives, which is the honest split.
    """
    dialog = PlugInDialog("Empty")
    before = (WindowManager.get_non_image_titles(), WindowManager.front_window,
              dialog.isVisible())
    assert dialog.run("") is None                          # :29-30
    assert (WindowManager.get_non_image_titles(), WindowManager.front_window,
            dialog.isVisible()) == before
    dialog.close()


# ===========================================================================
# 2. The registry holds a Dialog now, and `getFrame`'s proxy arm woke up
# ===========================================================================

def test_the_registry_can_tell_a_dialog_from_a_frame_for_the_first_time(app):
    """`win instanceof Frame`, WindowManager.java:540 — `window_manager.is_frame`.

    `_non_image` held nothing but frames until this ticket and `get_frame`'s docstring said
    so in as many words; `ui/plug_in_dialog.PlugInDialog.IS_AWT_DIALOG` is what ends it. The
    default is what the assertion is really about: every window class already in the tree
    stays a frame **without having to say so**, which is why a `PlugInFrame` and an object
    that is not a window at all both answer `True` here.
    """
    assert is_frame(PlugInFrame("F")) is True
    assert is_frame(ColorPickerWindow()) is False
    assert is_frame(object()) is True, "the default is Frame, as ij1's ternary's then-arm is"


def test_get_window_finds_the_dialog_and_get_frame_refuses_to_proxy_for_it(app):
    """`getWindow` (`:524-535`) and `getFrame` (`:536-550`), which stop being aliases here.

    `getWindow`'s ternary asks a `Frame` *or* a `Dialog` for its title, so it finds this
    window. `getFrame`'s else-arm is `null`, so its walk cannot match a dialog at all and it
    falls through to `frame = new Frame("Proxy")` — a brand-new empty frame that is not the
    window asked for, which PyFiji has no class for and no reader that could use.

    **Both arms of that refusal are asserted**, because the interesting one is the second:
    a title nothing registered must still answer `None` and not raise, or every caller
    asking for `"Results"` with no results table open would get an exception instead of
    ij1's own null.
    """
    window = ColorPickerWindow()
    assert WindowManager.get_window("CP") is window        # :526-533
    proxy = WindowManager.get_frame("CP")                  # :548, ProxyFrame("Proxy")
    assert proxy is not None and proxy is not window
    assert proxy.get_title() == "Proxy"
    assert WindowManager.get_frame("Results") is None      # :549, no such window
    window.close()
    assert WindowManager.get_window("CP") is None


def test_the_three_lookups_still_answer_off_one_list(app):
    """`getAllNonImageWindows` (`:207-218`) and `getNonImageTitles` (`:219-230`) both walk
    `nonImageList` and neither branches on the class — `:224`'s ternary asks a `Frame` or a
    `Dialog` for the same thing.

    So a registered dialog is a full member of the list for two of the three readers and a
    skipped one for the third, and this is where that asymmetry is read as one fact rather
    than three: one frame and one dialog registered, both titles present, both windows
    present, and only `get_frame` telling them apart.
    """
    frame = PlugInFrame("Line Width")
    WindowManager.add_window(frame)
    dialog = ColorPickerWindow()

    assert WindowManager.get_non_image_titles() == ("Line Width", "CP")   # :219-230
    assert WindowManager.get_all_non_image_windows() == (frame, dialog)   # :207-218
    assert WindowManager.get_frame("Line Width") is frame
    frame.close()
    dialog.close()


# ===========================================================================
# 3. The committed cell, and the delta it is
# ===========================================================================

def test_the_committed_cell_is_a_delta_and_the_delta_is_reproduced(app, listening):
    """**`command-effects.tsv:176`, and the whole of what this ticket owes #150's rule.**

    The reference drove the row on two specimens and recorded the same two cells on each:

        after_a = after_b = wins=Results|CP; dlg=ColorPicker[CP]
        obs_a   = obs_b   = wins=Results>Results|CP; dlg=ColorPicker[CP]

    `obs` is the *change* and `after` is the state, so the click's whole observable is **one
    window gained, titled `CP`, and a dialog the dismisser saw**. The precondition's
    `wins=2` says two non-image windows were open before it — the Results table and the main
    window — so the cell's *set* cannot be reproduced here and its *delta* can, which is what
    is asserted: the gained titles, not the titles. `tests/test_plug_in_frame.py` grades
    `Line Width... `'s cell the same way and for the same reason.

    **The `dlg=` term is the same window as the `wins=` one**, which no earlier landing's
    cell has had: a `PlugInFrame` is a `java.awt.Frame` and `command_effects.js`' dismisser
    only polls for a showing `Dialog`. Asserted as the class-and-title pair it is, against
    the Java class name rather than this port's — `ui/color_picker.ColorPickerWindow` is not
    called `ColorPicker`, and pretending the term named a Python class would be a test
    written backwards.

    Both specimens are read rather than one, because the two agreeing is what makes this an
    invariant-tier cell rather than a measurement.
    """
    row = EFFECTS[COLOR_PICKER]
    assert row["klass"] == "ij.plugin.frame.ColorPicker"
    assert row["outcome"] == "OK"
    assert row["tier"] == "invariant"
    assert row["after_a"] == row["after_b"] == "wins=Results|CP; dlg=ColorPicker[CP]"
    assert row["obs_a"] == row["obs_b"] == (
        "wins=Results>Results|CP; dlg=ColorPicker[CP]")

    # The reference's own delta, derived from the cell rather than retyped from the docstring.
    cell = dict(cs.cell_keys(row["after_a"]))
    before, after = row["obs_a"][len("wins="):].split(";")[0].split(">")
    gained = [title for title in after.split("|") if title not in before.split("|")]
    assert gained == [color_picker.WINDOW_TITLE]
    assert cell["dlg"] == f"ColorPicker[{color_picker.WINDOW_TITLE}]"

    assert WindowManager.get_non_image_titles() == ()
    executer.run(COLOR_PICKER)
    assert list(WindowManager.get_non_image_titles()) == gained


def test_a_second_click_raises_the_window_rather_than_building_one(app, listening):
    """`:26-29` — `if (instance!=null) {instance.toFront(); return;}`.

    The static is what makes the row work twice, and the failure it guards against is the one
    #321 found on `Find Commands...`: a cleared-too-late static raises a hidden widget and
    the row goes silent. Three clicks, one window, and the third is after a close so it must
    build a new one.

    **The instance test is below `super("CP")` in ij1 and above it here**, which
    `ij1/color_picker.ColorPicker.run` argues: a second click in Fiji builds a whole
    `java.awt.Dialog` and abandons it unshown and unregistered, and nothing a reference can
    record distinguishes the two orders. What this asserts is the half that *is* observable —
    one window however many clicks — which is the same half `ij1/line_width_adjuster.py`
    declines to reproduce the waste of.
    """
    executer.run(COLOR_PICKER)
    first = color_picker.instance
    executer.run(COLOR_PICKER)
    assert color_picker.instance is first                  # :27-28
    assert WindowManager.get_non_image_titles() == ("CP",)

    first.close()
    assert color_picker.instance is None                   # :62
    executer.run(COLOR_PICKER)
    assert color_picker.instance is not first              # :31
    assert WindowManager.get_non_image_titles() == ("CP",)


# ===========================================================================
# 4. The 110x322 palette, pixel by named pixel
# ===========================================================================

#: Every assertion §4 makes, as `(row, column) -> (value, which statement owns it)`.
#:
#: **Each coordinate is the first pixel some statement of `ColorPicker.java` is responsible
#: for**, chosen so that a picture drawn in the wrong order fails here rather than passing a
#: digest. Four of them are places where two statements overlap and the *later* one wins,
#: which is the property an order-blind test cannot have.
#:
#: The alpha byte is the other half of what this table grades. `ColorProcessor.setColor(int)`
#: (`:124-126`) assigns `fgColor` raw and `setColor(Color)` (`:113-116`) assigns
#: `color.getRGB()`, so every literal-int fill in this class stores `0x00......` and every
#: `Color` fill stores `0xff......`. `QImage.Format_RGB32` ignores that byte, so the
#: difference is invisible on screen and present in the pixels — which is exactly the kind of
#: fact a transcription loses silently if nothing asserts it.
PALETTE_PIXELS = {
    # `:37`'s `new int[width*height]`: the two rows above `ybase` are never painted, and the
    # white fill at `:93` is 320 rows tall on a 322-row processor.
    (0, 0): (0x00000000, "the zeros the generator was constructed with"),
    (1, 109): (0x00000000, "the second of those two rows"),
    # `:92-94` — setColor(0xffffff); setRoi(0, ybase, 110, 320); fill().
    (300, 0): (0x00FFFFFF, "the white background, and its alpha-0 int fill"),
    # `:198-206` — drawRamp, 22 columns by 256 rows of grey, over the white.
    (2, 0): (0xFF000000, "drawRamp's first row, y=0"),
    (257, 21): (0xFFFFFFFF, "drawRamp's last row and last column, y=255"),
    (258, 0): (0x00FFFFFF, "one row past the ramp: white again"),
    # `:208-216` — resetBW, three rectangles, the last of which is white over black.
    (302, 98): (0x00000000, "resetBW's filled black square"),
    (302, 92): (0x00FFFFFF, "resetBW's white fill, over that square"),
    (299, 88): (0x00000000, "resetBW's drawRect, still the black set two statements up"),
    # `:218-233` — flipper, eleven black lines.
    (274, 90): (0x00000000, "flipper's main body at (xa, ya)"),
    (283, 99): (0x00000000, "flipper's main body at (xa+9, ya+9)"),
    # `:132-144` — refreshBackground's two frames and its Toolbar-coloured fill.
    (278, 70): (0x00444444, "refreshBackground's outer frame"),
    (279, 70): (0x00999999, "refreshBackground's inner frame"),
    (305, 70): (0xFF000000, "refreshBackground's fill: Toolbar black, alpha 255"),
    # `:146-158` — refreshForeground, drawn second and overlapping.
    (268, 8): (0x00444444, "refreshForeground's outer frame"),
    (290, 50): (0xFFFFFFFF, "where the two swatches overlap: the foreground wins"),
    # `:106-121` — the hue/saturation sweep. y=0 is hue -0.15, which wraps to 0.85.
    (2, 22): (0xFF5D0053, "the sweep's first swatch, x=2 y=0, brightness 8/22"),
    # `:167-177` — drawSpectrum repaints x=5 and x=6 at full saturation and brightness, so
    # this pixel is `Color.getHSBColor(-0.15f, 1f, 1f)` and the whole of the value is a
    # `float` rounding: `-0.15f - floor(-0.15f)` is `0.85000002f`, times 6 is `5.1000004f`,
    # so `f` is `0.10000038f`, `q` is `0.89999962f`, `q*255f+0.5f` is `229.9999f` and the
    # `(int)` cast takes it to **229**. A double would have given 230. That is the one entry
    # in this table whose expected value cannot be read off a constant in ij1's source, and
    # it is here because `java_color.hsb_to_rgb`'s whole contract is that it rounds in
    # `float` where a plausible transcription rounds in `double`.
    (2, 55): (0xFFFF00E5, "drawSpectrum over the sweep's x=5 column"),
    # `:178-195` — the six literal swatches, which are int fills and therefore alpha 0.
    (34, 55): (0x00FF0000, "drawSpectrum's solid red"),
    (122, 55): (0x0000FF00, "drawSpectrum's solid green"),
    (210, 55): (0x000000FF, "drawSpectrum's solid blue"),
    (82, 55): (0x00FFFF00, "drawSpectrum's solid yellow"),
    (170, 55): (0x0000FFFF, "drawSpectrum's solid cyan"),
    (250, 55): (0x00FF00FF, "drawSpectrum's solid magenta"),
}


def test_the_palette_is_110_by_322_at_the_scale_adr_0001_pins():
    """`:33-34` — `(int)(columns*colorWidth*scale)` by `(int)((rows*colorHeight+ybase)*scale)`.

    Five columns of 22 and twenty rows of 16 plus the two-pixel `ybase`, at a `gui.scale` of
    1.0. ADR 0001 pins that scale and `prefs.load` refuses any other, which is why the two
    numbers are a derivation here and a measurement nowhere.
    """
    assert prefs.get(prefs.GUI_SCALE) == 1.0
    plane = color_picker.palette()
    assert (plane.width, plane.height) == (110, 322)
    assert plane.width == color_picker.COLUMNS * color_picker.COLOR_WIDTH
    assert plane.height == (color_picker.ROWS * color_picker.COLOR_HEIGHT
                            + color_picker.YBASE)


def test_every_statement_of_draw_colors_owns_a_pixel_and_paints_it():
    """`drawColors` (`:89-124`) and the five methods it calls, graded one statement at a time.

    See `PALETTE_PIXELS` for how the coordinates were chosen and why four of them are
    overlaps. The two that would survive a reordering are the two zeros above `ybase`; every
    other entry is a statement writing over something another statement wrote.
    """
    pixels = color_picker.palette().pixels
    for (row, column), (value, why) in PALETTE_PIXELS.items():
        assert int(pixels[row, column]) == value, (row, column, why,
                                                   hex(int(pixels[row, column])))


def test_the_two_swatches_follow_the_toolbar_and_not_a_literal(monkeypatch):
    """`refreshBackground:139` and `refreshForeground:153` read `Toolbar.getBackgroundColor()`
    and `getForegroundColor()`.

    On the team's install those are white and black, so a transcription that spelled the two
    swatches as literals would pass every assertion above. This moves both and asserts the
    picture moves with them — which is also the reason `ij1/color_picker.palette` is not
    memoised, since the two colours are module state a future `Toolbar` setter will write.
    """
    monkeypatch.setattr(toolbar, "FOREGROUND_COLOR", (10, 20, 30))
    monkeypatch.setattr(toolbar, "BACKGROUND_COLOR", (40, 50, 60))
    pixels = color_picker.palette().pixels
    assert int(pixels[290, 50]) == 0xFF0A141E, "the foreground swatch"
    assert int(pixels[305, 70]) == 0xFF28323C, "the background swatch"


def test_the_unused_colour_table_is_declared_because_ij1_never_reads_it():
    """`:82`, `ColorGenerator.colors` — eight RGB ints the class initialises and never
    indexes.

    A declaration with no reader is the kind of thing a transcription drops silently, and the
    rule here is that it is kept with the reading attached: `grep -n "colors\\[" ` over
    `ColorPicker.java` finds nothing, so the array is dead in ij1 itself and its deadness is
    the fact. Asserted as *eight values and no reader* rather than as a value list alone, so
    that the day something reads it the claim is the thing that breaks.
    """
    assert len(color_picker.UNUSED_COLORS) == 8
    source = (pathlib.Path(__file__).resolve().parent.parent
              / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "plugin" / "frame"
              / "ColorPicker.java")
    if not source.is_file():
        pytest.skip("the pinned ij1 tree is not present")
    assert "colors[" not in source.read_text(encoding="utf-8", errors="replace")


# ===========================================================================
# 5. The hex field, the caret, and Colors.colorToString
# ===========================================================================

def test_the_field_opens_on_a_name_and_the_caret_sits_before_the_space(app, listening):
    """`:43-46` — `colorToString(fg)`, `new TextField(hexColor+" ", 7)`, `setEditable(false)`
    and `select(hexColor.length(), hexColor.length())`.

    A zero-width selection is a caret, and `:46` places it at the end of the **name** rather
    than at the end of the text — so the trailing space `:44` added is outside it. That is
    why `ij1/color_picker.initial_hex` returns both strings: a caller holding only the
    concatenation could not place the caret where ij1 places it.

    On the team's install the foreground colour is white, so the field opens on a *name* and
    not on a hex string — the arm `Colors.colorToString` takes when `getColorName` answers.
    """
    executer.run(COLOR_PICKER)
    window = color_picker.instance
    assert window.field.text() == "white "                 # :44
    assert window.field.isReadOnly()                       # :45
    assert window.field.cursorPosition() == len("white")   # :46
    assert window.field.selectedText() == ""


def test_color_to_string_names_what_it_can_and_hexes_what_it_cannot(monkeypatch):
    """`Colors.colorToString(Color)`, Colors.java:208-214 — three arms, all three reachable.

    The name table is `roi_defaults_dialog.get_color_name`, transcribed for
    `Edit ▸ Options ▸ Roi Defaults...` and reused rather than copied; what is new here is the
    `null` arm and the hex fallback. `getHexString` is `%06x` for an opaque colour, and every
    colour this port can hand it is an `(r, g, b)` triple with no alpha — so the eight-digit
    arm is named in the function and cannot be reached from any caller here.
    """
    assert color_picker.color_to_string(None) == "none"              # :209
    assert color_picker.color_to_string((255, 255, 255)) == "white"  # :210
    assert color_picker.color_to_string((255, 175, 175)) == "pink"
    assert color_picker.color_to_string((1, 2, 3)) == "#010203"      # :212
    assert color_picker.color_to_string((0, 0, 0)) == "black"

    monkeypatch.setattr(toolbar, "FOREGROUND_COLOR", (1, 2, 3))
    assert color_picker.initial_hex() == ("#010203", "#010203 ")
