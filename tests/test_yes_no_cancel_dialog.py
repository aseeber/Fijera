"""`ij.gui.YesNoCancelDialog` — the three-button modal, both halves.

The transcription (`ij1/yes_no_cancel_dialog.py`) and its Qt host
(`ui/yes_no_cancel_dialog.py`), built together by
[#620](https://github.com/aseeber/PyFiji/issues/620) for `File ▸ Open Next` and wired
into `IJ.setupDialog`, `Histogram.setupDialog` and `RoiManager.delete` on the same
commit. The rows themselves are asserted in `tests/test_file_rows.py`,
`tests/test_non_blocking_dialogs.py`, `tests/test_histogram.py` and
`tests/test_roi_manager.py`; this file is about the class.

**Every literal is graded against ij1's own source** rather than restated, so a version
bump turns these red instead of leaving a port that quietly disagrees about a button.
`build/ij1src/ImageJ-1.54p/ij/gui/YesNoCancelDialog.java` is 142 lines and the whole of
it is read here except `paint`, `GUI.scale` and the six empty `WindowListener` methods,
which the module names as absences and `tools/silent_arms.py` counts.

Nothing here is `show()`n. `run_modal` is substituted, which is
`tests/test_generic_dialog_qt.py`'s rule and conftest's standing one: `exec()` opens a
window and then waits for a person, so a test that reached it would hang rather than
fail.
"""
from __future__ import annotations

import re
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

from pyfiji.ij1 import yes_no_cancel_dialog as ynd                   # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402

#: ij1's own file, read for every literal below.
SOURCE = (ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "gui"
          / "YesNoCancelDialog.java")


def line_of(n):
    """One line of ij1's source, 1-indexed, stripped — `tests/test_file_rows.py`'s helper."""
    return SOURCE.read_text(encoding="utf-8").split("\n")[n - 1].strip()


@pytest.fixture
def press():
    """Install a `show_listener` that presses one button and records the dialogs it saw.

    `conftest._no_leaked_dialog_door` clears the global afterwards. A test that wants the
    *absence* of a listener simply does not call this.
    """
    seen = []

    def install(button):
        def listener(d):
            seen.append(d)
            if button is not None:
                d.action_performed(button)
        ynd.show_listener = listener
        return seen

    return install


# ---------------------------------------------------------------------------
# 1. The constructor is the whole API
# ---------------------------------------------------------------------------

def test_the_constructor_shows_and_the_answer_is_readable_on_the_next_statement(press):
    """`:62-65` — `pack(); requestFocusInWindow(); centerOnImageJScreen(this); show();`

    `show()` on a modal AWT dialog blocks, so every call site in ij1 reads
    `cancelPressed()` off an object whose window is already gone. That is why
    `show_listener` is called from `__init__` and why this port has no `show` method: a
    transcription that invented one would have invented a statement order ij1 has not got.
    """
    seen = press("yes")
    d = ynd.YesNoCancelDialog(None, "T", "a message")
    assert seen == [d], "the listener ran inside the constructor"
    assert (d.yes_pressed, d.cancel_pressed) == (True, False)
    assert d.disposed is True, "closeDialog:87 ran on the way out"
    assert "show();" in line_of(65)


def test_the_box_with_no_host_raises_and_names_both_ways_to_install_one():
    """**The class with no fallback**, and this is the whole of what makes it different.

    `GenericDialog.showDialog` disposes without showing under macro options
    (`GenericDialog.java:1509-1512`) and `IJ.showMessage` prints to the console with no
    application (`IJ.java:816-817`). `YesNoCancelDialog` has neither, because its three
    buttons *are* its return value — so a default would be an answer, and an answer this
    port invented would silently discard an edited image on the No arm.
    """
    assert ynd.show_listener is None, "conftest shuts the door after every test"
    with pytest.raises(RuntimeError) as raised:
        ynd.YesNoCancelDialog(None, "T", "a message")
    said = str(raised.value)
    assert "show_listener" in said
    assert "ui/yes_no_cancel_dialog" in said, "the application's way"
    assert "GenericDialog.java:1509-1512" in said and "IJ.java:816-817" in said, (
        "the two classes that do have an arm, cited, so a reader can see the difference")
    assert "'T'" in said and "'a message'" in said, "what it was about to ask"


def test_the_parent_is_carried_and_never_used(press):
    """`:18`'s owner `Frame`, and the eleven call sites disagree about what it is.

    `NextImageOpener.java:92` passes an image window and `IJ.java:1271` the application.
    Kept on the object because it is the one argument that differs between them; used by
    nothing here, for `ui/generic_dialog.py`'s reason — ij1 gets its stacking from
    app-modality, so a Qt parent is mechanism rather than transcription.
    """
    press("no")
    sentinel = object()
    d = ynd.YesNoCancelDialog(sentinel, "T", "m")
    assert d.parent is sentinel
    assert (d.yes_pressed, d.cancel_pressed) == (False, False), "No is both false"


# ---------------------------------------------------------------------------
# 2. The relabelling, which is a test on the message
# ---------------------------------------------------------------------------

def test_a_message_starting_with_save_throws_the_callers_labels_away(press):
    """`:33-41`, and the discarded arguments are the finding.

    The four-argument constructor takes `yesLabel` and `noLabel`; a message beginning
    *Save* ignores both. So a caller cannot ask for a box saying Yes over a message that
    happens to start with those four characters, and `File ▸ Open Next` — whose message is
    *"Save changes to ..."* — shows Save / Don't Save / Cancel with the word Yes nowhere
    on it.
    """
    press("cancel")
    d = ynd.YesNoCancelDialog(None, "T", "Save changes to \"s.tif\"?", "  Aye  ", "  Nay  ")
    assert (d.yes_label, d.no_label, d.cancel_label) == (
        ynd.SAVE_YES_LABEL, ynd.SAVE_NO_LABEL, ynd.SAVE_CANCEL_LABEL)
    assert "Aye" not in d.yes_label and "Nay" not in d.no_label
    assert "Yes" not in (d.yes_label + d.no_label + d.cancel_label)

    plain = ynd.YesNoCancelDialog(None, "T", "Process all 17 images?")
    assert (plain.yes_label, plain.no_label, plain.cancel_label) == (
        ynd.DEFAULT_YES_LABEL, ynd.DEFAULT_NO_LABEL, ynd.CANCEL_LABEL)


def test_the_two_arms_spell_cancel_differently_and_that_is_ij1s(press):
    """`:36` against `:40` — `"  Cancel  "` and `" Cancel "`, two spaces against one.

    Worth an assertion because it is the kind of difference a transcription collapses by
    accident: one constant for Cancel would be the obvious design and would be wrong in
    the one arm a user actually sees on this tree's only row that reaches the class.
    """
    assert ynd.SAVE_CANCEL_LABEL != ynd.CANCEL_LABEL
    assert ynd.SAVE_CANCEL_LABEL.strip() == ynd.CANCEL_LABEL.strip() == "Cancel"
    assert f'new Button("{ynd.SAVE_CANCEL_LABEL}")' in line_of(36)
    assert f'new Button("{ynd.CANCEL_LABEL}")' in line_of(40)


@pytest.mark.parametrize("name,lineno", [
    ("SAVE_YES_LABEL", 34), ("SAVE_NO_LABEL", 35),
])
def test_every_button_literal_is_ij1s_own(name, lineno):
    """The relabelled arm's other two, read off the source rather than restated."""
    assert f'new Button("{getattr(ynd, name)}")' in line_of(lineno)


def test_the_default_labels_come_from_the_three_argument_constructor():
    """`:14` — `this(parent, title, msg, "  Yes  ", "  No  ")`, the defaults, graded."""
    assert f'"{ynd.DEFAULT_YES_LABEL}", "{ynd.DEFAULT_NO_LABEL}"' in line_of(14)


def test_the_prefix_is_four_characters_and_the_test_is_startswith():
    """`:33` — `msg.startsWith("Save")`. Not *contains*, and not a caller's flag."""
    assert line_of(33) == f'if (msg.startsWith("{ynd.SAVE_PREFIX}")) {{'


# ---------------------------------------------------------------------------
# 3. The platform tests
# ---------------------------------------------------------------------------

def test_the_button_order_is_a_platform_test_with_a_preference_named_beside_it(press):
    """`:48` — `IJ.isWindows() || Prefs.dialogCancelButtonOnRight`.

    ADR 0001 pins the target to a Windows desktop, so the first disjunct is true at every
    call this port can make and the second is unobservable — `ij1/prefs.py` has no such
    key. Written as the disjunction with the second half named rather than as a bare
    `True`, so the port does not make a claim about ij1 that ij1's source does not.
    """
    press("cancel")
    d = ynd.YesNoCancelDialog(None, "T", "m")
    assert IJ.is_windows() is True, "ADR 0001's platform"
    assert d.button_order == ("yes", "no", "cancel")                 # :49-51
    assert "Prefs.dialogCancelButtonOnRight" in line_of(48)
    # The other arm is ij1's and is unreachable here; its order is read off the source so
    # the transcription's tuple can be checked against it without a platform to run on.
    assert [line_of(n).rstrip(";").split(".add(")[1].rstrip(")")
            for n in (53, 54, 55)] == ["noB", "cancelB", "yesB"]


def test_the_macintosh_arm_is_recorded_and_not_taken(press):
    """`:57-58` — `if (IJ.isMacintosh()) setResizable(false)`.

    False on this platform, so the dialog is resizable here. The field exists because the
    host reads it (`ui/yes_no_cancel_dialog` calls `setFixedSize` only when it is false),
    which is the one way ij1's exception for one platform stays visible in a port that
    never takes it.
    """
    press("cancel")
    assert IJ.is_macintosh() is False
    assert ynd.YesNoCancelDialog(None, "T", "m").resizable is True
    assert "setResizable(false)" in line_of(58)


def test_the_message_font_is_two_points_larger_than_a_generic_dialogs():
    """`:27` — `new Font("Dialog", Font.PLAIN, 14)`.

    **14 and not 12.** `GenericDialog` takes the ImageJ frame's font
    (`GenericDialog.java:107-108`), which `ui/generic_dialog.DIALOG_FONT_SIZE` resolves to
    12; this class chooses its own, larger. `docs/wayfinder/font-faces.md:122` records the
    pair, and both resolve to Arial on this platform.
    """
    family, size = ynd.MESSAGE_FONT
    assert (family, size) == ("Dialog", 14)
    assert f'new Font("{family}", Font.PLAIN, {size})' in line_of(27)

    from pyfiji.ui.generic_dialog import DIALOG_FONT_SIZE
    assert size == DIALOG_FONT_SIZE + 2


def test_the_label_is_built_before_its_font_and_measures_nothing(press):
    """`:26-27`, and why `multi_line_label`'s `setText`/`setFont` item survives this class.

    ij1 constructs the `MultiLineLabel` and sets its font on the next statement, so the
    re-`measure()` that `setFont` does runs over `lineHeight == 0` and has nothing to
    recompute, and `repaint()` has no peer to repaint. The transcription stores the font
    instead, which is the same observable with one method fewer — a method with exactly
    one caller can be absent and *correct* for that caller.
    """
    press("cancel")
    d = ynd.YesNoCancelDialog(None, "T", "one\ntwo")
    assert d.message.lines == ["one", "two"]
    assert d.message.line_height == 0 and d.message.max_width == 0
    assert d.message_font == ynd.MESSAGE_FONT


# ---------------------------------------------------------------------------
# 4. The three answers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("button,yes,cancel", [
    ("yes", True, False), ("no", False, False), ("cancel", False, True),
])
def test_action_performed_is_two_booleans_and_no_is_the_fall_through(button, yes, cancel,
                                                                    press):
    """`:68-74`, and the No button having no arm is how three answers fit in two fields.

    No caller in ij1 tests for No: `NextImageOpener.open:93-101` and
    `IJ.setupDialog:1273-1289` both test cancel, then yes, then fall through.
    """
    press(None)
    d = ynd.YesNoCancelDialog(None, "T", "m")
    d.action_performed(button)
    assert (d.yes_pressed, d.cancel_pressed) == (yes, cancel)
    assert d.disposed is True, "closeDialog runs on every arm (:73)"


def test_the_close_box_is_cancel_and_nothing_can_tell_it_from_the_button(press):
    """`windowClosing:130-133` — `actionPerformed`'s cancel arm without the test.

    So a caller cannot distinguish the title bar's X from Cancel, which is what makes
    `NextImageOpener`'s *"Canceled"* the safe answer for a dialog the user walked away
    from.
    """
    press(None)
    d = ynd.YesNoCancelDialog(None, "T", "m")
    d.window_closing()
    assert (d.cancel_pressed, d.yes_pressed) == (True, False)
    assert d.disposed is True


def test_close_dialog_calls_the_disposer_the_host_hung_on_it(press):
    """`closeDialog:86-88` — `dispose()`, and the host supplies what that means.

    Package-private in ij1 and called from four places in the file; kept as a method
    because all four call sites are transcribed and collapsing it would make four
    statements into four different ones.
    """
    press(None)
    d = ynd.YesNoCancelDialog(None, "T", "m")
    calls = []
    d.disposer = lambda: calls.append(1)
    d.action_performed("no")
    assert calls == [1] and d.disposed is True


# ---------------------------------------------------------------------------
# 5. Four keys, and Enter is the one that reads the focus
# ---------------------------------------------------------------------------

def test_enter_reads_the_focus_and_falls_through_to_yes(press):
    """`:93-102` — the three arms are not symmetric.

    Cancel sets `cancelPressed`, No sets nothing, and *everything else* sets `yesPressed`
    — which includes an untouched dialog, because `:63` and `:125` both put the focus on
    the Yes button. `docs/wayfinder/recorded-defaults.md:167-169` records exactly this and
    is why the class is described there as having no default to **accept**: the default is
    an answer.
    """
    press(None)
    untouched = ynd.YesNoCancelDialog(None, "T", "m")
    assert untouched.focus_owner == "yes", ":63's requestFocusInWindow"
    untouched.key_pressed(ynd.VK_ENTER)
    assert untouched.yes_pressed is True

    for owner, yes, cancel in (("cancel", False, True), ("no", False, False)):
        d = ynd.YesNoCancelDialog(None, "T", "m")
        d.focus_owner = owner
        d.key_pressed(ynd.VK_ENTER)
        assert (d.yes_pressed, d.cancel_pressed) == (yes, cancel)
        assert d.disposed is True


@pytest.mark.parametrize("code,yes,cancel", [
    ("VK_Y", True, False), ("VK_S", True, False),
    ("VK_N", False, False), ("VK_D", False, False),
    ("VK_ESCAPE", False, True), ("VK_C", False, True),
])
def test_the_six_letter_keys_pair_up_two_to_an_answer(code, yes, cancel, press):
    """`:103-112`. **`S` for Save and `D` for Don't Save** — the relabelled arm's
    accelerators, which work just as well on a message that never says Save, because the
    test is on the key code and not on the button's text."""
    press(None)
    d = ynd.YesNoCancelDialog(None, "T", "m")
    d.key_pressed(getattr(ynd, code))
    assert (d.yes_pressed, d.cancel_pressed) == (yes, cancel)
    assert d.disposed is True


def test_a_key_the_class_does_not_know_answers_nothing(press):
    """The implicit fourth outcome of `keyPressed`: fall off the end, dialog still up.

    `:92`'s `IJ.setKeyDown(keyCode)` would still have run in ij1 — it is above the four
    tests and unconditional — and is a named absence here, so an unknown key does nothing
    at all rather than nothing visible.
    """
    press(None)
    d = ynd.YesNoCancelDialog(None, "T", "m")
    d.key_pressed(ord("Q"))
    assert (d.yes_pressed, d.cancel_pressed, d.disposed) == (False, False, False)


def test_escape_and_c_consume_the_pending_escape(press):
    """`:111`'s `IJ.resetEscape()` — the one statement in this class with an effect
    outside it.

    It is on the Escape arm only, and `VK_C` shares that arm, so pressing `c` clears a
    pending escape exactly as Escape does. The point of consuming it is that a macro or a
    filter polling `IJ.escapePressed()` afterwards must not see the same press twice.
    """
    for code in (ynd.VK_ESCAPE, ynd.VK_C):
        press(None)
        IJ.set_escape_pressed()                                      # IJ.java:2391
        assert IJ.escape_pressed() is True
        ynd.YesNoCancelDialog(None, "T", "m").key_pressed(code)
        assert IJ.escape_pressed() is False, "IJ.resetEscape, :111"


def test_key_released_is_a_whole_body_named_absence(press):
    """`:115-118` — `IJ.setKeyUp(keyCode)` and nothing else, and this port has no
    key-state store at all.

    Written rather than dropped because `ui/` subscribes to both edges: a port that
    silently had no release handler would differ from ij1 in a way nothing could see.
    """
    press(None)
    d = ynd.YesNoCancelDialog(None, "T", "m")
    assert d.key_released(ynd.VK_Y) is None
    assert (d.yes_pressed, d.cancel_pressed, d.disposed) == (False, False, False)
    assert "IJ.setKeyUp(keyCode)" in line_of(117)


def test_every_key_code_is_java_awt_event_key_events_own():
    """The seven codes, spelled here because `ui/` has to map Qt's onto them.

    **`VK_ENTER` is 10 and not 13**: AWT's Enter is the line feed, which is the kind of
    constant a port gets wrong once and never notices, since nothing else in this class
    reads a key.
    """
    assert (ynd.VK_ENTER, ynd.VK_ESCAPE) == (10, 27)
    assert (ynd.VK_C, ynd.VK_D, ynd.VK_N, ynd.VK_S, ynd.VK_Y) == (67, 68, 78, 83, 89)
    # The five letters are their ASCII upper-case points, which is `KeyEvent`'s rule for
    # VK_A..VK_Z and the reason only `VK_ENTER` needed looking up.
    for letter in "CDNSY":
        assert getattr(ynd, "VK_" + letter) == ord(letter)


def test_the_source_names_exactly_the_keys_this_port_handles():
    """Derived rather than listed: every `KeyEvent.VK_*` ij1's `keyPressed` tests has a
    constant here, and no constant here is absent from it.

    A key arm added upstream goes red rather than being silently unhandled, which for this
    class is the whole risk — an unknown key is the one outcome with no observable.
    """
    body = "\n".join(SOURCE.read_text(encoding="utf-8").split("\n")[89:113])
    named = set(re.findall(r"KeyEvent\.(VK_[A-Z]+)", body))
    assert named == {name for name in dir(ynd) if name.startswith("VK_")}


# ---------------------------------------------------------------------------
# 6. The Qt host
# ---------------------------------------------------------------------------

@pytest.fixture
def hosted(app, monkeypatch):
    """Install the real `ui/` host with `run_modal` substituted, and hand back the widget.

    Everything is exercised but Qt's nested loop: the `Marshal` emit, the `threading
    .Event`, the real `Ij1YesNoCancelDialog` build, the centring, the disposer wiring and
    the read-back. `app` is conftest's `QApplication`.
    """
    from pyfiji.ui import yes_no_cancel_dialog as ui_ynd

    built = []

    def make(answer):
        def fake_run_modal(dlg):
            built.append(dlg)
            if callable(answer):
                answer(dlg)
            return 0
        monkeypatch.setattr(ui_ynd, "run_modal", fake_run_modal)
        ui_ynd.install(None)
        return built

    yield make
    ynd.show_listener = None


def test_the_host_hop_carries_the_answer_back_on_the_object(hosted):
    """**The three answers come back on the object, not as a return value.**

    `exec()`'s int is discarded: ij1's caller reads `cancelPressed()` and `yesPressed()`
    off the dialog after `show()` returns, and the whole point of the two booleans is that
    they survive the window. So the host's job is to set them and get out of the way.
    """
    from PySide6.QtWidgets import QPushButton

    built = hosted(lambda dlg: dlg._buttons["cancel"].click())
    d = ynd.YesNoCancelDialog(None, "Process Stack?", "Process all 17 images?")
    assert len(built) == 1
    dlg = built[0]
    assert dlg.windowTitle() == "Process Stack?"
    assert d.cancel_pressed is True and d.yes_pressed is False
    labels = [w.text() for w in dlg.findChildren(QPushButton)]
    assert labels == [ynd.DEFAULT_YES_LABEL, ynd.DEFAULT_NO_LABEL, ynd.CANCEL_LABEL], (
        "the Windows order, laid out left to right")


def test_installing_twice_still_builds_one_box(hosted, app):
    """**The `Marshal` is process-wide and `connect` appends** — #620's one defect in `ui/`.

    A second `install` on the same bus left two `_open` slots on one signal, so one emit
    built **two** dialogs and ran both modally. On a user's desktop there is one
    `MainWindow` and the bug is unreachable; in one pytest process there are many, which is
    why this was found by an *ordering* — `tests/test_editor.py` before this file — rather
    than by any test asserting it.

    Driven here as the thing itself, so the guard cannot be removed silently: install, then
    install again, then raise one box and count. `ui/generic_dialog.install` has the same
    shape and no guard, which that method's docstring records as a declared debt.
    """
    from pyfiji.ui import yes_no_cancel_dialog as ui_ynd

    built = hosted(lambda dlg: dlg._buttons["cancel"].click())
    ui_ynd.install(None)                      # the second MainWindow, in effect
    ui_ynd.install(None)                      # and a third, to show it is not parity
    d = ynd.YesNoCancelDialog(None, "T", "m")
    assert len(built) == 1, "one emit, one `_open`, one window"
    assert d.cancel_pressed is True


def test_the_host_lays_out_the_two_flow_layouts_ij1_declares(hosted):
    """`:25` and `:32` — `FlowLayout(LEFT, 10, 10)` north, `FlowLayout(RIGHT, 15, 8)` south.

    **A `FlowLayout`'s gap is at both ends as well as between**, which
    `ij1/generic_dialog.panel_size` states and which a reading of *"gap between items"*
    gets wrong by two gaps. So each gap appears twice: as Qt's spacing and as its content
    margins. The child *sizes* are Qt's and are not asserted — this class has no
    `awt-peer-metrics.tsv` behind it, and inventing peer sizes would be writing down
    numbers no measurement in this tree supports.
    """
    from pyfiji.ui import yes_no_cancel_dialog as ui_ynd

    assert (ui_ynd.MESSAGE_HGAP, ui_ynd.MESSAGE_VGAP) == (10, 10)
    assert (ui_ynd.BUTTON_HGAP, ui_ynd.BUTTON_VGAP) == (15, 8)
    assert "FlowLayout(FlowLayout.LEFT, %d, %d)" % (
        ui_ynd.MESSAGE_HGAP, ui_ynd.MESSAGE_VGAP) in line_of(25)
    assert "FlowLayout(FlowLayout.RIGHT, %d, %d)" % (
        ui_ynd.BUTTON_HGAP, ui_ynd.BUTTON_VGAP) in line_of(32)

    built = hosted(lambda dlg: dlg._buttons["no"].click())
    ynd.YesNoCancelDialog(None, "T", "m")
    north, south = built[0].layout().itemAt(0).widget(), built[0].layout().itemAt(1).widget()
    assert north.layout().spacing() == ui_ynd.MESSAGE_HGAP
    assert north.layout().contentsMargins().top() == ui_ynd.MESSAGE_VGAP
    assert south.layout().spacing() == ui_ynd.BUTTON_HGAP
    assert south.layout().contentsMargins().top() == ui_ynd.BUTTON_VGAP


def test_the_host_sends_every_key_it_knows_to_the_transcription(hosted):
    """`keyPressEvent`, and **Qt's own Escape and Return handling is kept out**.

    `QDialog` maps Escape to `reject()` and Return to the default button — two answers
    this class has not got, because `:93-102`'s Enter reads *which button has the focus*.
    So a key the transcription knows is consumed here whether or not its arm did anything;
    what must not happen is Qt also rejecting the dialog, which would be a fourth way out.
    """
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent

    built = hosted(lambda dlg: dlg.keyPressEvent(
        QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier)))
    d = ynd.YesNoCancelDialog(None, "T", "m")
    assert d.cancel_pressed is True, "Escape reached `key_pressed`, :108-111"
    for button in built[0]._buttons.values():
        assert button.isDefault() is False and button.autoDefault() is False


def test_the_host_focuses_the_button_the_transcription_names(hosted):
    """`showEvent` — `:63`'s `requestFocusInWindow` and `:124-127`'s first-paint
    `requestFocus`, which ask for the same thing twice.

    ij1 asks twice because the first can fail on a window that is not showing yet. Asking
    once, at the point the second call is made, is why `firstPaint` is a named absence in
    the transcription rather than a field with one writer.
    """
    from PySide6.QtGui import QShowEvent

    asked = []

    def show_then_answer(dlg):
        for role, button in dlg._buttons.items():
            button.setFocus = (lambda r=role: asked.append(r))
        dlg.showEvent(QShowEvent())
        dlg._buttons["no"].click()

    hosted(show_then_answer)
    # The transcription's `focus_owner` is `:63`'s button and nothing else writes it, so
    # every ask the host makes must name that one. The *count* is not asserted: Qt raises
    # `showEvent` more than once for a dialog that is created and then run, which is ij1's
    # situation too — `:63` and `:125` are two asks for one focus — so the claim that can
    # be made is about which button and not about how many times. Whether Qt grants it is
    # a platform question and is not asserted at all.
    d = ynd.YesNoCancelDialog(None, "T", "m")
    assert asked and set(asked) == {d.focus_owner} == {"yes"}
    assert (d.yes_pressed, d.cancel_pressed) == (False, False), "No, after the focus ask"


def test_a_throw_inside_the_modal_run_leaves_cancel_and_releases_the_caller(hosted):
    """`_open`'s `except` is load-bearing rather than hygiene.

    A throw while building the widget would otherwise park the command thread on `wait()`
    for the session with no window to explain why — `ui/generic_dialog._open`'s reason.
    **Cancel is what it leaves behind**, because cancel is this class's own answer to a
    dialog that went away without being answered (`windowClosing:131`).
    """
    def boom(_dlg):
        raise RuntimeError("exploded inside the modal run")

    hosted(boom)
    d = ynd.YesNoCancelDialog(None, "T", "m")

    # The constructor **returned**, which is the assertion: the `Event` was set on the way
    # out of the `except`, so the caller is not parked on `wait()` for the session. Qt
    # prints the traceback from the slot rather than re-raising it through the emit, so
    # the throw is observable here only as the state it left — which is why `_open` sets
    # that state rather than relying on anything upstream to interpret a raise.
    assert (d.cancel_pressed, d.yes_pressed) == (True, False)
    assert d.disposed is True


def test_the_event_is_set_even_though_the_hop_ran_on_this_thread(hosted):
    """ADR 0009's synchronous entry point, for this seam.

    The `Marshal`'s `AutoConnection` delivers a same-thread emit **directly**, so the
    dialog is built, answered and finished *inside* the constructor and the `Event` is
    already set when the wait is reached. That is AWT's nested pump exactly, which is why
    there is no second code path here and no deadlock — `ui/generic_dialog.py`'s whole
    account, applied to a seam with three answers instead of two.
    """
    from pyfiji.ui import command_thread

    assert isinstance(threading.current_thread(), threading.Thread)
    hosted(lambda dlg: dlg._buttons["yes"].click())
    d = ynd.YesNoCancelDialog(None, "T", "m")
    assert d.yes_pressed is True
    assert command_thread.marshal().yes_no_cancel is not None, "the seam exists by name"
