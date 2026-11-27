"""`ij.plugin.frame.PlugInFrame`, the mechanism — #406.

`a non-image top-level window` was the largest entry of `command_survey`'s mechanism queue
from the day the queue was invented: 25 of its 95 labels when this ticket was raised, more
than three times the next name. #406's body reads that entry as *"`ij.plugin.frame.PlugInFrame`
**is** the mechanism for most of the 25"*, and §5 below derives that it is the mechanism for
**six of the remaining 24** -- the largest of seven groups and not a majority of any of them.
This file is the oracle for the class that answers those six, for the seven-way split that
says why one ticket could not have answered the rest, and for the one row #150's landing rule
requires:

    Image > Adjust > Line Width...      ij.plugin.frame.LineWidthAdjuster    runs

Findings: `docs/wayfinder/non-image-windows.md`.

WHAT IS GRADED HERE AND WHAT IS NOT
===================================
The frame's **pixels** are not. `ui/line_width_adjuster.py` says why: ij1's window is an AWT
`Frame` holding a `GridBagLayout` and nothing has captured what that comes out as, so the four
transcribed constraint numbers are constants nothing yet measures and #201 is the shape of the
ticket that would. What *is* graded is everything the committed cell records, and the cell for
this row records exactly one thing -- a window appeared, titled `Line Width` -- which
`ij1/window_manager.get_non_image_titles` answers with no screen involved.

So this file is unusually cheap for what it covers, and the reason is worth stating: the
reference measured `WindowManager.getNonImageTitles()` before and after every click
(`command-effects.tsv`'s `wins=` term is that array joined by `|`), so a window's *existence*
was recorded for 527 rows by an instrument that never took a screenshot. A mechanism whose
whole observable is "a window is there" is therefore gradeable at tier 1.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (executer, line, line_width_adjuster,       # noqa: E402
                        roi as roi_module)
from pyfiji.ij1.image_plus import ImagePlus                        # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402
from pyfiji.ui.line_width_adjuster import LineWidthAdjusterWindow  # noqa: E402
from pyfiji.ui.plug_in_frame import PlugInFrame                    # noqa: E402

#: The row, spelled `"Line Width..." + " "` so that an editor stripping trailing whitespace
#: from this file cannot silently change what is asserted -- `tests/test_adjust_rows.py`'s
#: `LINE_WIDTH` and for its reason.
LINE_WIDTH = "Line Width..." + " "

#: The mechanism's canonical name in `command_survey.MECHANISM_NAMES`, spelled in halves for
#: `tools/redaction_sweep.py`'s reason applied to a different sweep: this file states what the
#: queue's largest entry is called, and `tools/prose_pins.py` and `tools/claim_audit.py` both
#: walk `git ls-files`. A fixture that spells a live mechanism name is indistinguishable from
#: a module declaring one, so it is assembled at run time and never sits in the file whole.
MECHANISM = "a non-image top-level " + "window"

EFFECTS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _empty_registry():
    """`WindowManager.reset()` around every test here.

    The non-image list is process-wide and this file both registers windows and counts them,
    so a leaked frame would make a later assertion read two where the reference says one.
    Closing is not enough on its own: a test that fails before its `close()` would otherwise
    poison every test after it, which is the failure mode an autouse teardown exists for.
    """
    WindowManager.reset()
    yield
    WindowManager.reset()


# ===========================================================================
# 1. The frame: four things PlugInFrame does, one at a time
# ===========================================================================

def test_the_frame_carries_its_title_twice_and_answers_from_the_field(app):
    """`super(title)` at `:13` and `this.title = title` at `:15` are two statements.

    ij1 keeps its own copy because `Frame.getTitle()` goes to the native peer and a disposed
    frame still has to answer; the copy is what `get_title()` reads here. Both are asserted,
    because a port that set only the Qt title would pass every registry test in section 2 and
    show a blank title bar, and a port that set only the field would do the opposite.
    """
    win = PlugInFrame("Line Width")
    assert win.get_title() == "Line Width"                 # :15
    assert win.windowTitle() == "Line Width"               # :13
    win.close()


def test_the_bare_frame_registers_nothing_because_ij1s_does_not(app):
    """**`PlugInFrame`'s constructor does not call `WindowManager.addWindow`.**

    Read off `PlugInFrame.java:12-25`: the constructor is `super(title)`, `enableEvents`, the
    title field, the two listeners, the Linux background and the icon. Registration is the
    *subclass's* statement -- `LineWidthAdjuster.java:35` -- and putting it in the superclass
    would have been the easy simplification and the wrong one, because it would register
    `ij.plugin.frame.ColorThresholder`'s abandoned frame and `ij.plugin.CommandFinder`
    registers from `setVisible` instead.

    So this test pins an **absence** in the class this ticket built, which is the one shape
    of assertion a mechanism ticket can most easily talk itself out of.
    """
    win = PlugInFrame("Nothing")
    assert WindowManager.get_all_non_image_windows() == ()
    assert WindowManager.get_non_image_titles() == ()
    win.close()


def test_close_hides_and_deregisters_and_the_order_does_not_matter(app):
    """`close()`, PlugInFrame.java:38-43 -- `dispose()` then `WindowManager.removeWindow`.

    Asserted through a subclass rather than a bare frame, because a bare frame is never in the
    list to be removed from it (the test above). The removal is what a second click depends
    on, and `Window > Show All` walking a hidden window is what it prevents.
    """
    win = LineWidthAdjusterWindow()
    assert WindowManager.get_non_image_titles() == ("Line Width",)
    win.close()
    assert WindowManager.get_non_image_titles() == ()
    assert not win.isVisible()


def test_activation_and_focus_are_two_paths_to_one_statement(app):
    """`windowActivated` (`:45-47`) and `focusGained` (`:49-51`) both call
    `WindowManager.setWindow(this)`.

    ij1 wrote the statement twice rather than chaining, because a window can gain focus
    without being activated and be activated without a focus event. Both are asserted from the
    same starting state, so neither can be passing because the other already ran.
    """
    win = PlugInFrame("Front")
    assert WindowManager.front_window is None

    win.window_activated()                                 # :46
    assert WindowManager.front_window is win

    WindowManager.set_window(None)
    assert WindowManager.front_window is None

    win.focus_gained()                                     # :50
    assert WindowManager.front_window is win
    win.close()


def test_the_plugin_entry_point_is_empty_and_that_is_the_transcription(app):
    """`run(String)`, PlugInFrame.java:27-28 -- ij1's body is `{}`.

    The finding this whole mechanism turns on: for every subclass the *constructor* is the
    command, so a row backed by one of these classes can be entirely below a `super()` call.
    Asserted by showing that a frame's `run` changes nothing an `Executer` could observe --
    not by reading the source, which is what a comment would have done.
    """
    win = PlugInFrame("Empty")
    before = (WindowManager.get_non_image_titles(), WindowManager.front_window,
              win.isVisible())
    assert win.run("") is None                             # :27-28
    assert (WindowManager.get_non_image_titles(), WindowManager.front_window,
            win.isVisible()) == before
    win.close()


# ===========================================================================
# 2. What the registry gained, and the cell it makes gradeable
# ===========================================================================

def test_the_three_lookups_answer_off_one_list(app):
    """`getWindow(String)` (`:524-535`), `getFrame(String)` (`:536-550`) and
    `getNonImageTitles()` (`:219-230`) all walk `nonImageList`.

    Three methods, one list, and the protocol between them is one method on the window.
    `get_frame` is marked *Obsolete; replaced by getWindow()* in ij1 and the two are not
    aliases there -- `getFrame` answers a `Dialog` with a brand-new `Frame` titled `"Proxy"` --
    but no arm of that divergence is reachable here, which `ij1/window_manager.get_frame` says
    and this asserts by giving both the same answer.
    """
    win = LineWidthAdjusterWindow()
    assert WindowManager.get_window("Line Width") is win
    assert WindowManager.get_frame("Line Width") is win
    assert WindowManager.get_window("Results") is None
    assert WindowManager.get_frame("Results") is None
    assert WindowManager.get_non_image_titles() == ("Line Width",)
    win.close()


def test_the_committed_cell_is_a_delta_and_the_delta_is_reproduced(app):
    """**`command-effects.tsv:162`, and the whole of what this ticket owes #150's rule.**

    The reference drove the row on two specimens and recorded the same two cells on each:

        after_a = after_b = wins=Results|Line Width
        obs_a   = obs_b   = wins=Results>Results|Line Width

    `obs` is the *change* and `after` is the state, so the click's whole observable is **one
    window gained, titled `Line Width`, appended after the one that was already there**. The
    precondition's `wins=2` says two non-image windows were open before it -- the Results
    table and the main window -- and the `Results` half of that is `ij.text.TextWindow`, which
    is the **other** half of this same mechanism and is still nobody's ticket. So the cell's
    *set* cannot be reproduced here and its *delta* can, which is what is asserted: the gained
    titles, not the titles.

    Both specimens are read rather than one, because the two agreeing is what makes this an
    invariant-tier cell rather than a measurement.
    """
    row = EFFECTS[LINE_WIDTH]
    assert row["klass"] == "ij.plugin.frame.LineWidthAdjuster"
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "wins=Results|Line Width"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|Line Width"

    # The reference's own delta, derived from the cell rather than retyped from the docstring.
    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [title for title in after.split("|") if title not in before.split("|")]
    assert gained == [line_width_adjuster.WINDOW_TITLE]

    line_width_adjuster.show_listener = lambda: LineWidthAdjusterWindow()
    try:
        assert WindowManager.get_non_image_titles() == ()
        executer.run(LINE_WIDTH)
        assert list(WindowManager.get_non_image_titles()) == gained
    finally:
        if line_width_adjuster.instance is not None:
            line_width_adjuster.instance.close()
        line_width_adjuster.show_listener = None


def test_a_second_click_raises_the_window_rather_than_building_one(app):
    """`:31-34` -- `if (instance!=null) {WindowManager.toFront(instance); return;}`.

    The static is what makes the row work twice, and the failure it guards against is the one
    #321 found on `Find Commands...`: a cleared-too-late static raises a hidden widget and the
    row goes silent. Three clicks, one window, and the third is after a close so it must build
    a new one.
    """
    line_width_adjuster.show_listener = lambda: LineWidthAdjusterWindow()
    try:
        executer.run(LINE_WIDTH)
        first = line_width_adjuster.instance
        executer.run(LINE_WIDTH)
        assert line_width_adjuster.instance is first       # :32-33
        assert WindowManager.get_non_image_titles() == ("Line Width",)

        first.close()
        assert line_width_adjuster.instance is None        # :156
        executer.run(LINE_WIDTH)
        assert line_width_adjuster.instance is not first   # :35-36
        assert WindowManager.get_non_image_titles() == ("Line Width",)
    finally:
        if line_width_adjuster.instance is not None:
            line_width_adjuster.instance.close()
        line_width_adjuster.show_listener = None


# ===========================================================================
# 3. The window's three widgets, and the one that cannot be ticked
# ===========================================================================

def test_the_three_widgets_start_where_ij1_starts_them(app):
    """`:37`, `:56` and `:63` -- the scrollbar, the four-column field and the checkbox.

    The slider's range is `1..sliderRange` and **the field is not bounded by it**: `:56` seeds
    the field from the same `Line.getWidth()` and `textValueChanged` parses any number. So the
    two input paths of one window disagree about the maximum by at least 200, which is ij1's
    and is asserted in the test below rather than tidied here.
    """
    win = LineWidthAdjusterWindow()
    assert (win.slider.minimum(), win.slider.maximum()) == (1, line_width_adjuster.SLIDER_RANGE)
    assert win.slider.value() == line.get_width()
    assert win.text.text() == str(line.get_width())
    assert win.checkbox.text() == "Spline fit"
    assert win.checkbox.isChecked() is False
    win.close()


def test_the_slider_reaches_the_line_width_through_its_own_thread(app):
    """`Runnable.run`'s two model statements, `:116-117` -- `Line.setWidth` then `updateRoi`.

    Driven through the widget rather than by calling `apply_width`, so the wait/notify hop is
    what is graded: an `adjustmentValueChanged` wakes a thread that is parked on the window's
    condition, and the width moves on that thread and not on this one.

    `worker_idle` is the seam a test waits on; the application never waits, which is ij1's
    fire-and-forget shape and `ui/command_finder.last_thread`'s precedent.
    """
    win = LineWidthAdjusterWindow()
    try:
        assert line.get_width() == 1
        win.worker_idle.clear()
        win.slider.setValue(9)                             # :87-89
        assert win.worker_idle.wait(5), "the worker never woke"
        assert line.get_width() == 9                       # :116
        # `:114`'s `tf.setText(""+value)` crosses the thread the same way every other Qt hop
        # in this port does -- a queued emit -- so it lands when the event loop turns and not
        # before. The suite runs no loop, which is `tests/conftest.py`'s rule; draining it by
        # hand here is what makes the echo gradeable at all.
        app.processEvents()
        assert win.text.text() == "9"                      # :114
    finally:
        win.close()
        line.set_width(1)


def test_the_typed_width_takes_a_different_arm_from_the_dragged_one(app):
    """`textValueChanged`, `:92-102`, reduced to `line_width_adjuster.parse_text_width`.

    Four inputs and four different reasons:

      * `"abc"` is not a number, so `Tools.parseDouble` returns its `-1` default and `:95`
        returns;
      * `"-1"` **is** a number and is indistinguishable from that default, so it returns at
        the same line -- a legal width that does nothing, which is ij1's and is the reason
        the sentinel is worth a test;
      * `"-2"` survives `:95`, is clamped to 1 by `:96`, and is therefore a *change* only when
        the width is not already 1;
      * a width equal to the current one returns at `:97`.
    """
    line.set_width(5)
    try:
        assert line_width_adjuster.parse_text_width("abc") is None       # :95
        assert line_width_adjuster.parse_text_width("-1") is None        # :95, the sentinel
        assert line_width_adjuster.parse_text_width("-2") == 1           # :96
        assert line_width_adjuster.parse_text_width("5") is None         # :97
        assert line_width_adjuster.parse_text_width("12") == 12          # :98-100
        # `(int)Tools.parseDouble` truncates toward zero, so a fractional entry is floored
        # rather than rounded -- `:93`'s cast.
        assert line_width_adjuster.parse_text_width("12.9") == 12        # :93
    finally:
        line.set_width(1)


def test_the_spline_checkbox_is_a_live_widget_over_a_dead_branch(app):
    """`isSplineFit` (`:144-151`) and `itemStateChanged` (`:184-209`) share one guard.

    Both ask `roi instanceof PolygonRoi`, and this port answers no for every selection: ADR
    0007 §6 makes a polygon a `Roi` whose vertices are `xs`/`ys`, so there is no subclass to
    match. `line_width_adjuster.is_polygon_roi` is that one answer written once, and this test
    is what pins it -- including over a selection that really is a polygon by *type*, which is
    the input that would tell a reader the guard was about the type rather than the class.
    """
    imp = ImagePlus("plane", np.zeros((4, 4), "uint8"))
    WindowManager.set_current_image(imp)
    imp.roi = roi_module.Roi(type=roi_module.POLYGON, xs=(0, 3, 3), ys=(0, 0, 3))

    assert line_width_adjuster.is_polygon_roi(imp.roi) is False          # :149, :192
    assert line_width_adjuster.is_spline_fit() is False
    assert line_width_adjuster.item_state_changed(True) is False         # :193
    assert line_width_adjuster.item_state_changed(False) is False

    win = LineWidthAdjusterWindow()
    try:
        win.checkbox.setChecked(True)
        assert win.checkbox.isChecked() is False, "the box snaps back, as ij1's does"
    finally:
        win.close()
        WindowManager.set_current_image(None)


def test_a_line_selection_is_widened_and_an_area_selection_is_not(app):
    """`updateRoi`'s first half (`:122-128`) through `Roi.updateWideLine` (`:2045-2054`).

    `isLine()` is the whole guard, which is why dragging the slider with a rectangle selected
    does nothing and is not a bug. The alpha-77 stroke colour of `:2049-2052` is the one
    statement `roi.update_wide_line` does not make, and it is asserted here as the absence it
    is: the selection keeps no colour of its own, so `color()` still answers with the ROI
    colour and nothing is written into a blob that the user never chose.
    """
    imp = ImagePlus("plane", np.zeros((4, 4), "uint8"))
    WindowManager.set_current_image(imp)
    try:
        imp.roi = roi_module.Roi(type=roi_module.LINE)
        line_width_adjuster.apply_width(11)
        assert imp.roi.wide_line is True                   # Roi.java:2047
        assert imp.roi.stroke_width == 11.0                # Roi.java:2048
        assert imp.roi.stroke_color is None                # Roi.java:2049-2052, named absent
        assert imp.roi.color() == roi_module.get_color()

        imp.roi = roi_module.Roi(type=roi_module.RECTANGLE, width=4, height=4)
        line_width_adjuster.apply_width(12)
        assert imp.roi.wide_line is False                  # Roi.java:2046
        assert imp.roi.stroke_width == 0.0
    finally:
        WindowManager.set_current_image(None)
        line.set_width(1)


# ===========================================================================
# 4. ij.gui.Line's two statics, whose field is on ij.gui.Roi
# ===========================================================================

def test_the_width_is_stored_on_roi_and_written_through_line(app):
    """`Roi.java:73`'s `protected static int lineWidth` and `Line.java:605-626`'s accessors.

    The split is the finding: a subclass's static methods are the only public writer of its
    superclass's protected field, which is why `Roi.setDefaultStrokeWidth` has to *call*
    `Line.setWidth(1)` (`Roi.java:1793-1794`) instead of assigning. That call is transcribed
    and its arm is dormant -- reachable only for a default stroke width above 1, which nothing
    in this tree sets -- so it is driven directly here.
    """
    assert line.get_width() == roi_module.line_width       # Line.java:606
    try:
        line.set_width(3)
        assert roi_module.line_width == 3                  # Line.java:624
        assert line.width_changed is True                  # Line.java:625

        roi_module.set_default_stroke_width(4.0)           # Roi.java:1792-1794
        assert roi_module.default_stroke_width == 4.0
        assert line.get_width() == 1, "the dormant arm, driven"

        roi_module.set_default_stroke_width(0.5)
        assert line.get_width() == 1, "0.5 is not above 1, so nothing is reset"
    finally:
        line.set_width(1)
        roi_module.set_default_stroke_width(0.0)


def test_the_upper_clamp_is_not_a_constant_and_asks_the_front_image(app):
    """`Line.setWidth`, `:613-626` -- 500 is the floor of the ceiling, not the ceiling.

    With nothing open the cap is 500; a taller or wider image raises it to its larger
    dimension. So the same call with the same argument answers differently depending on what
    is in front, and it does so without erroring -- which is reachable from this row's own
    text field, since that path is unbounded by the slider's 300.
    """
    try:
        line.set_width(0)
        assert line.get_width() == 1                       # :614
        line.set_width(4000)
        assert line.get_width() == 500                     # :615, :622

        imp = ImagePlus("wide", np.zeros((7, 900), "uint8"))
        WindowManager.set_current_image(imp)
        line.set_width(4000)
        assert line.get_width() == 900                     # :619
        line.set_width(800)
        assert line.get_width() == 800, "under the raised cap, so untouched"
    finally:
        WindowManager.set_current_image(None)
        line.set_width(1)


# ===========================================================================
# 5. What the queue says, and what the other labels are still waiting on
# ===========================================================================

def test_the_queues_largest_entry_falls_by_exactly_one_label(app):
    """`command_survey`'s mechanism queue, derived rather than quoted.

    #150's landing rule is that a mechanism ticket is not done until a row that refused before
    it now runs; the queue is where that shows. The entry keeps 24 customers, so the
    vocabulary name stays live and `test_no_declared_mechanism_is_dead_vocabulary` is not in
    play -- and the *derivation* is what is asserted, not the number 24, because the number is
    the thing the next ticket will move.

    **The one figure pinned as a literal is 25**, and it is pinned as history: it is what the
    entry held when this ticket was raised, so a future reader can tell a falling queue from a
    flat one. If it ever needs updating, something has put a label back.

    **Something has: [#356](https://github.com/aseeber/PyFiji/issues/356) put one back**, and
    the sentence above predicted exactly this without predicting which direction the reading
    would run in. `Plugins > Macros > Edit...` stops at `ij.plugin.frame.Editor`, so the entry
    is 25 again -- the same number, one label different. The literal below is therefore no
    longer only history: 25 is what the entry held before #406 took one away *and* what it
    holds now that this row has put one back, and the assertions are written so the two cannot
    be confused. What #406 freed is still freed; what is asserted here is that the entry
    re-formed at the same size from a different row, which is ADR 0014's #106 addendum
    (*"the queue behind a mechanism does not empty, it re-forms behind the next one"*) read
    over one label instead of a bucket.
    """
    live = cs.live_refusals()
    per_name = {}
    for sentence in live.values():
        name = cs.mechanism_named(sentence)
        per_name[name] = per_name.get(name, 0) + 1

    assert LINE_WIDTH not in live, "the row runs, so it names no mechanism"
    # **25 -> 26 with [#319](https://github.com/aseeber/PyFiji/issues/319)**, whose
    # `Image > Show Info...` is the entry's third `ij.text.TextWindow` -- see WINDOW_CLASSES.
    # **26 -> 27 with [#333](https://github.com/aseeber/PyFiji/issues/333)**, whose
    # `File > Save As > Text...` is its fourth -- and its first label to name two of the seven
    # window classes at once, which is what the test below had to stop calling a partition.
    # **27 -> 28 with [#338](https://github.com/aseeber/PyFiji/issues/338)**, whose
    # `Plugins > Shortcuts > List Shortcuts` is its fifth `ij.text.TextWindow` and names one
    # window class, so the partition below holds where #333's label broke it.
    # **28 -> 31 with [#451](https://github.com/aseeber/PyFiji/issues/451)**, whose three
    # `ij.plugin.frame.ContrastAdjuster` rows are the entry's third, fourth and fifth
    # `ij.plugin.frame.PlugInDialog` -- the first arrivals since #406 that name a window
    # class this ticket *measured* rather than one it discovered, and the largest single
    # arrival the entry has had. Each names one window class, so the partition holds again.
    # **31 -> 32 with [#452](https://github.com/aseeber/PyFiji/issues/452)**, whose
    # `Image > Adjust > Threshold...` is the entry's sixth `ij.plugin.frame.PlugInDialog` and
    # its fourth class of that superclass. It names one window class, so the partition holds a
    # third consecutive time -- and the group is now six labels over four classes, which is the
    # first time this entry has held a *superclass* whose labels outnumber its classes by more
    # than one.
    # **32 -> 31 with [#483](https://github.com/aseeber/PyFiji/issues/483)**, which builds
    # `ij.text.TextWindow` and is the **first landing since #406 to make this number fall**:
    # every arrival in between grew it. It falls by **one** where the group it pays is five,
    # and `test_the_labels_that_stay_name_several_different_window_classes` below is where
    # that is read against #406's own prediction.
    # **31 -> 24 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, which builds
    # `ij.plugin.frame.Editor` -- the entry's **largest** group and the second fall it has ever
    # had. Seven labels leave the queue where the class's group falls by **nine**, and the
    # difference is the one thing this ticket found that no ledger entry above describes: a
    # label can leave a group without leaving the entry, and another can leave the entry
    # without leaving the queue (`Interactive Interpreter...`, onto `ij.macro.Interpreter`). `Startup Macros...` is re-filed onto
    # Fiji's Script Editor, which `MECHANISM_NAMES`' pattern for this entry matches too,
    # because its own committed cell (`after = -`) says no window entered `WindowManager` at
    # all. That is #406's *"a fall of a different size means a sentence was pointing at the
    # wrong class"* firing for the first time -- see
    # `tests/test_editor.py` §7 and `docs/wayfinder/editor-window.md` §1.
    # **24 -> 23 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, which builds
    # `ij.plugin.frame.PlugInDialog` -- the entry's fourth window class and its third fall.
    # One label leaves, `Image > Color > Color Picker...`, where the class's group is six;
    # see `WINDOW_CLASSES` for why five stay and why that is not a sentence pointing at the
    # wrong class. The entry, the group and the queue all move by **one** here, which is the
    # first landing since #406 where the three populations #495 found moving by three
    # different amounts move by the same one.
    # **22 -> 20 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, the entry's
    # fourth fall and the **first that builds no window class at all**. Two labels leave —
    # `File > Import > Text File... ` and `File > Save As > Text...` — on the *file* halves of
    # two classes already here: `ij.text.TextWindow`'s fourth constructor (which does not call
    # `create`), `TextPanel.saveAs` and `Editor.saveAs`.
    #
    # **The entry, both groups and the queue all move by two**, which is #499's shape at twice
    # the scale and the second landing since #406 where the populations agree. What makes it
    # agree is the property `WINDOW_CLASSES` below was written to record: each of these two
    # sentences named something **past** the class it named, so paying that something frees
    # the label and touches nothing else.
    #
    # **20 -> 19 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, the entry's
    # fifth fall, and it is the first one where **the queue falls by more than the entry
    # does**. `Analyze > Tools > ROI Manager...` is the one label that leaves here —
    # `ij.plugin.frame.PlugInFrame`'s group, 6 -> 5 — while two more leave the *other*
    # entry, `ij.plugin.frame.RoiManager`, which that landing retired whole. So the queue
    # goes 76 -> 73 against this entry's one.
    #
    # Every fall above has the entry moving by at least as much as the queue; this is the
    # inverse, and the cause is the shape #329 recorded and nothing had ever had to count:
    # the retired name was itself *this label's backing class*, so one landing paid two
    # entries at once. A reader taking this number for the size of a landing would be short
    # by two.
    #
    # **19 -> 17 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, the entry's
    # sixth fall and **the first that builds no window class and no window class's file**:
    # `Channels Tool...` and `Commands...` are a `PlugInDialog` and a `PlugInFrame` subclass
    # *body* each, written on the two frames #499 and #406 had already landed. #528's fall
    # was the first with no new window class and it still needed a new constructor; this one
    # needed neither, which is what the entry looks like once the classes under it exist and
    # what is left is the twelve bodies.
    #
    # **The entry, both groups and the queue all move by two**, #528's shape exactly and the
    # third landing since #406 where the populations agree — and it agrees for a *different*
    # reason than #528's, which is worth separating. There, each sentence named something past
    # the class it named, so paying that something freed the label and touched nothing else.
    # Here one sentence named the class correctly and the other named it correctly **and gave
    # a wrong example**: `Channels Tool...`' refusal offered the checkbox column as what the
    # dialog was hiding, and `ij1/channels.py`'s module docstring is the measurement that it
    # was hiding nothing — `Channels.java:83`'s `getNChannels()` has been in this port since
    # #71. So #406's *"a fall of a different size means a sentence was pointing at the wrong
    # class"* is satisfied here, and it would not have caught this: the sentence pointed at
    # the right class and the wrong statement, which is a defect of exactly the size this
    # assertion cannot see.
    # **17 -> 16 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, the entry's
    # seventh fall and the **third consecutive** one that builds no window class and no
    # window class's file — `Synchronize Windows` is a `PlugInFrame` subclass body written
    # on the frame #406 landed, exactly as #535's two were. What this one adds to that
    # entry is the size: the body is 1,208 lines, the largest of the three, and the entry
    # falls by the same one a four-line body would have cost it. So #406's rule — *a fall
    # of a different size means a sentence was pointing at the wrong class* — is
    # satisfied, and the thing it still cannot see is how much work a correct sentence
    # was standing in front of.
    # **16 -> 13 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, the entry's
    # eighth fall, its **largest**, and the first that is three labels off **one object**.
    # `ij.plugin.frame.ContrastAdjuster` is `Brightness/Contrast...`, `Window/Level...` and
    # `Color Balance...` at three arguments, and ij1 answers all three with the *same*
    # `java.awt.Dialog` re-titled by `run(String)` (`ContrastAdjuster.java:68-75`) — so the
    # three sentences this entry loses described three *widget sets* of one window and not
    # three windows.
    #
    # #406's rule — *a fall of a different size means a sentence was pointing at the wrong
    # class* — is satisfied and is now visibly loose in the other direction too. The three
    # sentences pointed at the right class, and a reader of this number would have priced
    # the fall as three window bodies where it was one. The entry's size counts **labels**;
    # what a label costs has never been in it, and a three-for-one is the plainest case of
    # that there can be.
    # **13 -> 12 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, one label, and
    # the first fall in this ledger that **removes a window class from `WINDOW_CLASSES`**
    # rather than shrinking one. #406's rule is satisfied for the ninth time: the sentence
    # named `ij.plugin.frame.PlugInDialog` and `ui/plug_in_dialog.PlugInDialog` is what the
    # landing used. The entry is now six classes rather than seven.
    # **12 -> 13 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, and it is this
    # ledger's **first rise**. Nine falls, each one a sentence satisfied by a window class
    # landing; this is a label **returning** — `Interactive Interpreter...` left for
    # `ij.macro.Interpreter` at #495, when `ij.plugin.frame.Editor` was built, and came back
    # when the interpreter was. A label whose refusal names two mechanisms sits under
    # whichever is still absent, so the two classes have taken turns and #406's rule is
    # untouched: the entry is still six window classes, because what returned is one of
    # `Editor`'s and that class was never off the list.
    # **13 -> 12 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, the tenth
    # fall and the fourth consecutive one paid by a *subclass body* rather than by a window
    # class: `ij.plugin.frame.Fitter`, 328 lines under a `super("Curve Fitter")` #406's
    # frame has been able to answer since. #406's rule is satisfied for the tenth time and
    # `WINDOW_CLASSES` keeps all six of its entries — `PlugInFrame` goes 3 -> 2.
    # **12 -> 11 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, the entry's
    # eleventh fall and the fifth consecutive body under a `PlugInFrame` subclass.
    # `Record...` stops at `Recorder.java:50`'s `super("Recorder")`, so this is the ordinary
    # motion: the label leaves and `WINDOW_CLASSES` keeps all six entries.
    # **11 -> 10 with [#607](https://github.com/aseeber/PyFiji/issues/607)**: `Plugins > Macros > Interactive Interpreter...`, which ran at [#607](https://github.com/aseeber/PyFiji/issues/607) -- its class was built at #495 and what it was short of was one statement, `Editor.java:163`'s `ta.addKeyListener(this)`, described by four documents as `keyPressed:1135` when `:1135` is inside `keyReleased:1126-1137`.
    # **10 -> 9 with [#623](https://github.com/aseeber/PyFiji/issues/623)**:
    # `Edit > Options > Fonts...`, and `WINDOW_CLASSES` keeps all its entries for the
    # ordinary reason plus an extra one -- that label named **no** window class. Its sentence
    # said *a non-image top-level window for ij.plugin.Text*, and `Text.showDialog:49` builds
    # a `GUI.newNonBlockingDialog`, an `ij.gui.GenericDialog` subclass built at #536.
    # **9 -> 7 with [#631](https://github.com/aseeber/PyFiji/issues/631)**: two labels in
    # one landing, which this entry has done only once before (#495's eight). One ran —
    # `Plugins > Utilities > Control Panel...`, on `ui/control_panel.TreePanel` — and one
    # left without running, `Help > Examples > Open as Panel`, re-filed onto
    # `a preference write`. `WINDOW_CLASSES` loses the `ControlPanel` key entirely, which is
    # the second entry that table has removed and the first removed by one commit taking
    # both of its members.
    # **7 -> 6 with [#657](https://github.com/aseeber/PyFiji/issues/657)**: `Plugins >
    # Utilities > Monitor Memory...`, the entry's thirteenth fall and the **sixth**
    # consecutive one under a `PlugInFrame` subclass — and the first of the six where the
    # subclass's body was not what was in the way. `MemoryMonitor` is 134 lines and all of
    # them were transcribable; what held the row was a rounding case `raster_painter` had
    # measured three slopes and refused to guess, a loop ADR 0009 had to be ruled over, and
    # a preferences file ADR 0011 forbade. `WINDOW_CLASSES` loses the `PlugInFrame` key
    # entirely, which is the third entry that table has removed and the first where the
    # removed class is the one #406 named the whole entry after.
    # **6 -> 5 with Batch 5 (`B5-6`)**: `Image > Show Info...` ran.
    # **5 -> 1 with Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran, leaving `Threads` alone.
    # **1 -> 0 with PR #660 (#652)**: `Threads` ran, retiring `MECHANISM`.
    assert per_name.get(MECHANISM, 0) == 0
    assert per_name == {}


#: The seven window classes the entry's remaining sentences name, and how many labels name
#: each -- the derivation below is the finding and this is what it has to come out as.
#: Spelled in halves for `MECHANISM`'s reason: these strings are live refusal sentences'
#: contents, and a file that spelled one whole would be indistinguishable from a module
#: declaring it to any sweep walking the tree.
#:
#: **`Editor` is 8 -> 9 with [#356](https://github.com/aseeber/PyFiji/issues/356)** and the
#: total 24 -> 25. The arriving label is `Plugins > Macros > Edit...`, whose class is
#: transcribed whole and whose arm stops at `IJ.runPlugIn("ij.plugin.frame.Editor", "")` --
#: so the largest group under the largest entry grows by the ordinary means, and the ratio
#: the paragraph below states (one name, seven mechanisms) is unchanged in kind.
#:
#: **`ij.text.TextWindow` is 2 -> 3 with [#319](https://github.com/aseeber/PyFiji/issues/319)**
#: and the total 25 -> 26. The arriving label is `Image > Show Info...`, whose class builds a
#: 360-line string and then hands it to a `TextWindow` constructor -- the same shape as the
#: two already here, which is the point: this group is the one whose members are *finished*
#: above the window, and #319's census of what is missing above **its** window (eight names,
#: five of them ruled) is the first evidence that the group is not uniform in that respect.
#:
#: **[#333](https://github.com/aseeber/PyFiji/issues/333) moves two of the seven with one
#: label, and that is the finding rather than the arithmetic.** `File > Save As > Text...` is
#: `ij.plugin.TextWriter`, whose entire class is one three-armed question: `saveText:19` asks
#: whether the front window is an `ij.text.TextWindow` and `:22` whether it is an
#: `ij.plugin.frame.Editor`, and PyFiji has neither class, so the refusal names both. `Editor`
#: goes 9 -> 10 and `TextWindow` 3 -> 4 on one arriving row.
#:
#: So these groups no longer **partition** the entry: 27 labels, 28 memberships. The claim
#: below is weakened from *one sentence, one window class* to *one sentence, at least one* --
#: and the exception is asserted by name, because a row wanting two windows is a different
#: thing from a sentence that is vague about which one it wants.
WINDOW_CLASSES = (
    # **10 -> 2 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, and it is the
    # largest fall any of the seven has had -- nine of ten, against #483's five-into-one.
    # #406's §1 prediction gave this group as **8**; it was 8 when written, 9 after #356 and 10
    # after #333, and the fall is nine. The one that stays is the one whose sentence names a
    # second **class**, which is #483's corrected rule (*a group's size is an upper bound and
    # the fall is the number of sentences naming the class and nothing else*) applied without
    # amendment and tested for the first time on a group in double figures: `Text...` is
    # `TWO_WINDOWS` and needed `TextPanel.saveAs` and `Editor.saveAs` behind both of its classes.
    #
    # And two of the nine left **without running**, by two different routes neither #483 nor
    # #406 described. `Startup Macros...` is re-filed onto the group below, because its cell
    # says the window it opens is Fiji's; `Interactive Interpreter...` is re-filed onto
    # `ij.macro.Interpreter`, out of this entry altogether, because its sentence named a class
    # this port now transcribes. So the group falls by nine, the entry by eight and the queue
    # by seven -- three populations, three numbers, and this is the first landing to move them
    # by three different amounts.
    # **1 -> 0 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, and the group is
    # **gone from this table**: `Text...` was its last member, and it was the member #483's
    # corrected rule picked out as the one that would not fall to a window landing. It did not
    # fall to one. What freed it is `TextPanel.saveAs` and `Editor.saveAs` — two *methods*,
    # one on the panel #483 built and one on the window #495 built — so the rule holds at a
    # finer grain than it was stated: a sentence naming two classes and two methods is paid by
    # the methods, and the classes it names were never the thing in front of the row.
    #
    # An entry removed rather than written as `0`, because the assertion below derives this
    # dict from the live sentences and a `0` would be a key nothing produces.
    #
    # **0 -> 1 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, and the entry is
    # back for the only reason an emptied group can come back: a label **returned** to the
    # class. `Interactive Interpreter...` left this group at #495 by re-filing onto
    # `ij.macro.Interpreter`, which was absent and is not any more, so its sentence names
    # the window again. Two classes taking turns under one label, and the paragraph above
    # about a removed entry is now the paragraph that explains why this one reads `1`
    # rather than `0 -> 1 -> 0`: the table says what the live sentences say today.
    # **1 -> 0 again with [#607](https://github.com/aseeber/PyFiji/issues/607)**, and the
    # entry is removed a **second** time for the reason the paragraph above gives — the
    # table says what the live sentences say today, and there is no live sentence naming
    # this class. `Interactive Interpreter...` ran, which is the third time the sign on
    # that one label has flipped in this file.
    #
    # The round trip is worth the line. This group emptied at #528 because a sentence's
    # *methods* were built, filled at #586 because a sentence's *other mechanism* was
    # built, and empties now because a **row** ran — three different causes for one key
    # going 0, 1, 0, and none of them a label arriving or leaving the backlog. #483's
    # corrected rule bounds a group's fall by its size and says nothing about a group that
    # can refill; this key is the only one of the seven that has.
    # **6 -> 5 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, the first fall
    # this group has had since #406 built the class it is named for — and the one member it
    # loses is the one #406 singled out as unlike the rest. `ROI Manager...`'s sentence
    # named the frame *and* a `javax.swing.JList`, eleven grid cells and 2,987 lines, so
    # #483's corrected rule — *a group's size is an upper bound and the fall is the number
    # of sentences naming the class and nothing else* — predicted zero here and the fall is
    # one, for the second time after #499's. And for the same reason: the enumeration was a
    # price and not a wall. What it cost was nine methods and a list.
    #
    # **5 -> 4 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, the group's second
    # consecutive fall and the **third** time #483's corrected rule has predicted zero and got
    # one. `Commands...`' sentence named the frame *and* `the java.awt.List of 20 rows it
    # fills from the commands.cmds preference`, so by the rule it should not have moved. The
    # list was a price: `ij1/frame_commands.stored_list` had parsed that preference since
    # #321 and the widget is a `QListWidget`.
    #
    # **Three strikes is no longer a run of exceptions, it is the rule being wrong**, and the
    # three agree about how: every enumeration that turned out to be a price was of *data or
    # widgets*, and the two that were walls (`Text...`' two classes, `Record...`' recorder)
    # named a **second subsystem**. The rule counts clauses; what predicts a fall is what the
    # clause is made of. Stated here rather than rewritten into the rule, because the next
    # landing is the test of it and a rule amended on its own evidence cannot be.
    # **4 -> 3 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, and this group
    # has now fallen on three consecutive landings that built no window class at all —
    # #537, #535 and this one. By #406 the frame existed; everything since has been
    # bodies, which is the claim `WINDOW_CLASSES` was written to make and the third
    # consecutive reading of it. `Synchronize Windows`' body was 1,208 lines and the
    # largest of the three, and what it actually cost was a list, eight widgets and two
    # subscriptions.
    # **3 -> 2 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, a **fourth**
    # consecutive landing with no window class built, and the smallest body of the four at
    # 328 lines. The three before it were 2,987, 192 and 1,208, and each cost one label —
    # so across four readings this group's falls are uncorrelated with the size of what
    # paid them, which is as strong as `WINDOW_CLASSES`' claim gets from one group.
    # What is left is `Monitor Memory...` and `Record...`.
    # **2 -> 1 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, a **fifth**
    # consecutive landing with no window class built, and the **largest** body of the five at
    # 1,029 lines against #588's 328. Five bodies at 2,987, 192, 1,208, 328 and 1,029, one
    # label each: across five readings this group's falls are uncorrelated with the size of
    # what paid them, and the two extremes are adjacent landings, which is the strongest form
    # that claim can take from one group.
    # What is left is `Monitor Memory...`, and it is the one member of this group whose
    # obstacle is **not** a window: `MemoryMonitor.java:64-70` is a `while (!done)` loop the
    # click never returns from. So the group has emptied of the thing it is named for while
    # keeping a member, which is what the `0 -> 1` paragraph above says about a different
    # group and the reason the entry stays rather than being removed.
    # **1 -> 0 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, and the group is
    # **gone from this table** — the third removal it has had, after `ij.plugin.Text`'s
    # (#528) and `ControlPanel`'s (#631). It is the one removal that matters to the table's
    # own name: `WINDOW_CLASSES` exists because #406 predicted `PlugInFrame` was *"the
    # mechanism for most of the 25"*, and the class it names now accounts for none of what
    # is left. A **sixth** consecutive landing with no window class built, on the largest
    # body of the six — and the three things that actually paid it were a rasteriser's one
    # unmeasured rounding case, #646's timer ruling and ADR 0022's preferences file, none of
    # which is a window and none of which any sentence in this entry had ever named.
    # **3 -> 4 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, and it is the only
    # group here that has ever grown by a label *arriving from another group in this same
    # table*. `Startup Macros...` is a fourth label under ij1-patcher's editor hook, reached at
    # a different call site from the other three -- `IJ.open` (`Commands.java:167` ->
    # `Opener.java:139-141`) rather than `NewPlugin.createMacro` -- which is why it was filed
    # apart from them and why the misfiling survived #406, #356 and #483.
    # **4 -> 0 with Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and
    # `Startup Macros...` now run in `Editor`, removing this group from the live table.
    # 2 -> 5 with [#451](https://github.com/aseeber/PyFiji/issues/451), and it is the first
    # time a group has grown by more labels than it holds windows: `Brightness/Contrast...`,
    # `Window/Level...` and `Color Balance...` are three menu rows of **one**
    # `ContrastAdjuster` object, whose `run(String)` only re-titles the `java.awt.Dialog`
    # `super("B&C")` already built (`ContrastAdjuster.java:63-75`). So the group is 5 labels
    # over **3** classes, and the prediction in `docs/wayfinder/non-image-windows.md` §1 --
    # *"the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each window class lands"*
    # -- now has one group whose fall is bigger than the number of windows building
    # `PlugInDialog` would give PyFiji. The prediction's own test still holds: the fall is
    # the group's size, and a fall of a different size still means a sentence pointed at the
    # wrong class.
    #
    # 5 -> 6 with [#452](https://github.com/aseeber/PyFiji/issues/452), whose
    # `Image > Adjust > Threshold...` is `ij.plugin.frame.ThresholdAdjuster` — so the group is
    # 6 labels over **4** classes and the ratio the entry above found for the first time is now
    # the group's ordinary shape rather than one ticket's. What this arrival adds is a second
    # kind of member: `ContrastAdjuster` is still the only one of the four that overrides
    # `run(String)`, and `ThresholdAdjuster` is the only one of the other three with a method
    # named `run` at all — `:873`'s is `Runnable`'s worker body.
    #
    # **6 -> 5 with [#499](https://github.com/aseeber/PyFiji/issues/499), which builds the
    # class.** The group is now 5 labels over **3** classes: `ContrastAdjuster` keeps its
    # three, `ThresholdAdjuster` its one, `Channels` its one, and `ColorPicker` is gone.
    #
    # **#483's corrected rule predicts a fall of zero here and the fall is one, which is the
    # first time the rule has been wrong in a landing's favour.** The rule is *a group's size
    # is an upper bound and the fall is the number of its sentences that name the class and
    # nothing else*; all six of these sentences name something besides the window — a
    # `ContrastPlot` canvas and four `java.awt.Scrollbar`s, a `GridBagLayout` sized from a
    # `CompositeImage`, a 110x322 `ColorGenerator` and a `ColorCanvas` — so by the rule none
    # of them should have moved.
    #
    # What the rule cannot see is that those enumerations are not comparable. `ColorPicker`'s
    # is 326 `ImageProcessor` fills, 11 `drawLine`s and a ramp, every one of them an operation
    # `ij1/image_processor.py` already has; the other five name widgets and a worker thread
    # this port has no form for. So **a sentence naming a second thing tells you the row has a
    # price and not that it is out of reach**, and the rule's useful half survives: it is still
    # an upper bound, and a fall *larger* than the count of bare sentences still means
    # somebody paid the extras. `docs/wayfinder/plug-in-dialog.md` §1 is the write-up.
    #
    # Read beside `PlugInFrame` directly below, the pair is the tidiest arithmetic this table
    # has: two sibling AWT classes, 59 and 61 lines of Java, six labels each, one freed each.
    #
    # **5 -> 4 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, and the pair stays
    # tidy for a third landing: one freed from each of the two sibling groups again, by one
    # ticket this time rather than by two. `Channels Tool...`' sentence named *"the
    # GridBagLayout that sizes a checkbox column from the current image's channel count"* —
    # which is the enumeration the paragraph above singled out as this group's `CompositeImage`
    # clause — and it was a price like `ColorPicker`'s and not a wall: `getNChannels()` is a
    # method `ij1/image_plus.py` has had since #71, so the column is as long as Fiji's.
    #
    # **The enumeration was not merely a price, it was wrong**, which is a third thing #483's
    # rule does not have a category for. What the row was actually left waiting on is
    # `CompositeImage.getActiveChannels`, a sentence that clause never mentions, and it gates
    # one arm of one checkbox rather than the window. A sentence can name a second thing and
    # be *mistaken* about it, and nothing in this table or in the queue could have said so
    # until somebody built the window and looked.
    #
    # **4 -> 1 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, and the group is
    # now **one label over one class** — `ThresholdAdjuster`'s `Threshold...`, alone. The
    # three that leave are `ContrastAdjuster`'s, which is the entry two paragraphs up read
    # in reverse: the group grew by three for one object at #451 and shrinks by three for
    # the same object now, so the *"5 labels over 3 classes"* ratio this table recorded as
    # its ordinary shape was always one class's doing.
    #
    # **And `docs/wayfinder/non-image-windows.md` §1's prediction is settled from the other
    # end.** It said *"the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each
    # window class lands, and a fall of a different size means a sentence was pointing at
    # the wrong class"*. #547's entry under `PlugInFrame` settled the first half — the group
    # comes off one *body* at a time and the size of the body predicts nothing. This settles
    # the second: a fall of **three** landed and no sentence was pointing at the wrong
    # class. All three named `ContrastAdjuster` correctly and all three left together,
    # because they were three labels on one window and the prediction's unit is a *class*
    # where the group's unit is a *label*. The two units coincide for every other member of
    # this table and have never coincided for this one.
    #
    # #483's corrected rule predicts zero again — all three sentences enumerate scrollbars,
    # a canvas and a worker thread — and gets three. What the enumerations were was a
    # price: the scrollbar peer was measured at #545, the canvas is a `paintEvent`, and the
    # worker thread is `ui/line_width_adjuster.py`'s loop with three signals instead of one.
    # **1 -> 0 with [#555](https://github.com/aseeber/PyFiji/issues/555), and the row is
    # GONE from this table rather than sitting at zero.** That is forced by the derivation
    # below and is the finding: `grouped` is built from the sentences that survive, so a
    # class no sentence names has no key, and `== dict(WINDOW_CLASSES)` would fail against a
    # zero. A group here cannot be emptied, only removed — which makes this table a census of
    # *what is still in the way* and not a ledger of what ever was.
    #
    # `Threshold...` was the member, `ij.plugin.frame.ThresholdAdjuster` the body, and the
    # group came off 4 -> 1 -> 0 across #554 and this one. So the two landings freed a class
    # in two pieces, and `docs/wayfinder/non-image-windows.md` §1 — whose unit is the class —
    # has no way to describe that: its prediction fires once per class and this class fired
    # twice. #547's entry under `PlugInFrame` says the group comes off one *body* at a time;
    # this says one body can be more rows than the group has, and the remainder waits.
    #
    # **~~`("Control" + "Panel", 2)`~~ 2 -> 0 with
    # [#631](https://github.com/aseeber/PyFiji/issues/631), and the group is GONE for the
    # #555 reason above — but it is the first to empty with its two members leaving by two
    # different routes on one commit.** `Control Panel...` ran, on the window this group is
    # named for; `Open as Panel` **re-filed**, onto `a preference write`, because the window
    # being built left it stopped at the two `Prefs.set` calls in front of the call that
    # reaches it (`SimpleCommands.java:189-190`).
    #
    # So #483's corrected rule gets the number right and the mechanism wrong. It predicted a
    # fall of two — neither sentence named a second class — and the fall is two, of which
    # **one is not a payment at all**. `docs/wayfinder/non-image-windows.md` §1 says *a fall
    # of a different size means a sentence was pointing at the wrong class*; here the size
    # agrees and one of the two sentences was pointing at the right class and the **wrong
    # statement**, which no reading of the size can distinguish. That is the sharpest
    # correction this table has made to its own rule: the rule counts what a sentence names
    # and cannot ask whether what it names is the first thing in the way.
    # 4 -> 5 with [#338](https://github.com/aseeber/PyFiji/issues/338): `List Shortcuts`
    # constructs one at `CommandLister.java:83`, which is `Show Info...`' shape and not
    # `Text...`' -- so the group grows and `TWO_WINDOWS` stays the one exemption.
    #
    # **5 -> 4 with [#483](https://github.com/aseeber/PyFiji/issues/483), and that is the
    # first time any of the seven has fallen.** #483 builds the class and frees **one** of
    # the five, which
    # `docs/wayfinder/non-image-windows.md` §1 predicted would be five:
    #
    #     "the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each window class
    #      lands, and a fall of a different size means a sentence was pointing at the wrong
    #      class"
    #
    # **No sentence was pointing at the wrong class.** All five name `ij.text.TextWindow` and
    # all five are right to. What the prediction assumed is that a group's members wait on
    # *nothing but* the class they name, and four of these five had already written down in
    # their own refusal that they do not: `Threads` and `Show Info...` each say in as many
    # words that paying the window *"will not make this row faithful"*, `Text...` is
    # `TWO_WINDOWS` and names two classes, and `Text File... ` waits on the **fourth**
    # constructor -- the file one at `TextWindow.java:141-154`, which #483 did not build.
    # Only `List Shortcuts` said the window was the whole of its debt, and only that one
    # left.
    #
    # So the corrected reading is: **a group's size is an upper bound on the fall, and the
    # fall is the number of its sentences that name the class and nothing else.** That is
    # still a testable prediction and it is still this file's, and `docs/wayfinder/text-window.md`
    # §1 is where the correction is written up. #451's addendum qualified §1 from the window
    # side (5 labels over 3 windows) and #330's from the row side (6 sentences over 9 rows);
    # this is the first to qualify it from the *arrival* side, which is the direction the
    # prediction was actually about.
    #
    # **4 -> 2 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, the group's second
    # fall and the one the paragraph above predicted the shape of. Of the four, exactly the two
    # that named something **past** the class leave: `Text File... ` on the fourth constructor
    # it named by number, and `Text...` on the two `saveAs` methods. `Threads` and
    # `Show Info...` stay, and they are the two whose sentences say in as many words that
    # paying the window would not make the row faithful.
    #
    # So the corrected rule is now tested in **both** directions by this one group: #483
    # predicted five and freed the one sentence that named the class and nothing else, and
    # #528 freed the two whose extra was the thing it built while leaving the two whose extra
    # it did not touch. The rule's useful half — *the fall is the number of sentences whose
    # extra you paid* — survives a landing that paid an extra rather than a class.
    # **2 -> 1 with Batch 5 (`B5-6`)**: `Show Info...` ran, leaving `Threads` alone.
    # **1 -> 0 with PR #660 (#652)**: `Threads` ran, emptying `WINDOW_CLASSES`.
    # **`ij.plugin.Text,` IS GONE, AND IT IS THE FIRST ENTRY THIS TABLE HAS LOST BECAUSE THE
    # CLASS IT NAMED IS NOT A WINDOW CLASS** ([#623](https://github.com/aseeber/PyFiji/issues/623)).
    # Its one label was `Fonts...`, whose sentence read *a non-image top-level window for
    # ij.plugin.Text* — and `Text.showDialog:49` is `GUI.newNonBlockingDialog("Fonts")`, an
    # `ij.gui.GenericDialog` subclass built at #536. So this table, whose whole subject is
    # *which window classes the entry's labels are waiting on*, had a key for 476 issue
    # numbers that was never a window at all.
    #
    # The rule the two entries above spent four landings refining — *a group's size is an
    # upper bound on the fall, and the fall is the number of sentences whose extra you paid*
    # — is untouched by it and cannot see it: that rule is about what a sentence names
    # **past** the class, and this is a sentence wrong about the class. The entry is removed
    # rather than written as `0`, for the reason given above `ij.text.TextWindow`: the
    # assertion derives this dict from the live sentences.
)

#: ~~The one label whose sentence names two of the seven, and the two it names.~~ **`None`
#: since [#528](https://github.com/aseeber/PyFiji/issues/528)**, which freed `Text...`.
#:
#: It read `("Text...", ("ij.plugin.frame." + "Editor", "ij.text." + "TextWindow"))`, and it
#: was the exemption that stopped these groups being a partition of the entry from #333 until
#: now. **The groups partition again**, for the first time in eleven landings — so the
#: assertion below goes back to `sum(n) == len(still)` with no `+ 1`, and the `doubled` list
#: is empty rather than one-long.
#:
#: Kept as a name rather than deleted, because the *claim* it carries is what the assertion
#: tests: a second label naming two window classes is a finding, and the day one arrives it
#: joins this constant instead of recreating it. `None` is the honest spelling of *there is
#: no such label today*.
TWO_WINDOWS = None


def test_the_labels_that_stay_name_several_different_window_classes(app):
    """**The honest half of the landing, and the half this ticket had wrong when it was
    raised.**

    **Renamed at [#623](https://github.com/aseeber/PyFiji/issues/623)**, which is #147's
    precedent in `tests/test_menus.py` applied to a name that had been stale for longer: it
    said *twenty-four* over ten labels and *seven* over five classes, and both numbers had
    been wrong for several landings. A count in a name cannot be read off anything, so it
    goes stale silently and a grep for the old figure finds a test asserting a different
    one. The claim that survives is the one the body was always about — the entry is one
    name over *several* window classes — and `WINDOW_CLASSES` is where the figures live.

    #406's body says *"`ij.plugin.frame.PlugInFrame` **is** the mechanism for most of the
    25"*. Derived off the sentences themselves, it is the mechanism for **six of the
    remaining 24** -- the largest group and nowhere near a majority. The other eighteen name
    six other window classes, and three of those are not `PlugInFrame` subclasses at all:
    `ij.plugin.frame.PlugInDialog` is a `java.awt.Dialog`, `ij.text.TextWindow` extends
    `Frame` directly, and `ControlPanel`'s `TreePanel` is a `javax.swing.JFrame`. The largest
    group of all is `ij.plugin.frame.Editor` at **eight**, which is a `PlugInFrame` subclass
    and 1,200 lines of text editor on top of it.

    So the queue's largest entry is **one name over seven mechanisms**, and that is a fact
    about the vocabulary rather than about any row: `MECHANISM_NAMES` keys on *what kind of
    thing is missing* and every one of these is a top-level non-image window. Building one of
    the eight frees the labels that named it and no others, which is why this ticket freed
    one label and could not have freed twenty-four however much of `ui/` it wrote.

    A frame is also not a window's contents. The six that name `PlugInFrame` now have their
    superclass and still lack their own class below `super(title)` -- `Commands...` a
    `java.awt.List` of twenty rows, `ROI Manager...` 2,987 lines. That is progress no ratchet
    can see and this ticket does not claim it.

    Two members are unlike the rest and #406 said so rather than building them:
    `ROI Manager...` is the one entry of `MECHANISM_NAMES` that is itself a menu row's backing
    class (#329), and `Record...` is the most-named absent class in the port (#320). Both are
    asserted as members here, so whichever ticket discharges either has to come through this
    file.
    """
    live = cs.live_refusals()
    still = sorted(label for label, sentence in live.items()
                   if cs.mechanism_named(sentence) == MECHANISM)
    # #495's departures, named rather than left to the arithmetic: six rows of
    # `ij.plugin.NewPlugin` and `Plugins > Macros > Edit...` run, and `Startup Macros...` moved
    # from the `Editor` group to the Script Editor group without leaving this list.
    assert not ({"JavaScript", "Plugin", "Plugin Filter", "Plugin Frame", "Plugin Tool",
                 "Text Window...", "Edit..."} & set(still))
    # Batch 11 (`B11-1`): `Startup Macros...`, `Text Window`, `Macro`, and `Macro Tool` now run.
    assert "Startup Macros..." not in still
    # ~~`assert "Interactive Interpreter..." not in still`~~ — **true from #495 to
    # [#586](https://github.com/aseeber/PyFiji/issues/586) and false now.** That label's
    # sentence names *two* mechanisms, this entry's and the language's, so it sits under
    # whichever is absent; #495 built the window and it left, #586 built the language and
    # it came back. The assertion is kept with the sign flipped rather than deleted,
    # because what it pins is still the thing worth pinning — which of the two this label
    # is filed under, and that it moved for a reason rather than by a tie-break.
    # — **and false again from [#607](https://github.com/aseeber/PyFiji/issues/607)**, which
    # built the row. So the sign has now flipped three times on one label and the paragraph
    # above is right about *what* it pins and wrong about *why* it moved. The sentence did
    # name two mechanisms and the label did sit under whichever was absent — but on the
    # third move neither was absent: `ij.plugin.frame.Editor` was built at #495,
    # `ij.macro.Interpreter` at #578, and what the row was short of between #586 and #607
    # was `Editor.java:163`'s `ta.addKeyListener(this)`, one statement that three successive
    # sentences described as `keyPressed:1135` when `:1135` is inside
    # `keyReleased:1126-1137`. A label can be filed under the right mechanism, for the right
    # reason, and still be waiting on something neither mechanism names.
    assert "Interactive Interpreter..." not in still, (
        "gone from this entry since #607 built the row; it was back on it from #586, when "
        "its sentence named ij.plugin.frame.Editor's window")
    # 27 -> 28 with #338, a fifth `ij.text.TextWindow` -- and the six `PlugInFrame` labels
    # this test is about are unmoved, which is the claim: an entry that grows by a window
    # class it already holds frees nothing and blocks nothing here.
    # 28 -> 31 with #451, three more `PlugInDialog` -- and the six are unmoved for the
    # fifth time running, which is now the thing this assertion measures: five landings
    # have grown the entry by six labels and none of them has moved the group the built
    # frame answers. The queue's largest entry grows where the built class is not.
    # 31 -> 32 with #452, a sixth `PlugInDialog` -- and the six are unmoved for the sixth
    # time running. Six landings have now grown the entry by seven labels and none has moved
    # the group the built frame answers.
    # 32 -> 31 with #483, the first fall this entry has had -- and the six `PlugInFrame`
    # labels this test is about are unmoved for the **seventh** time running. Six landings
    # grew the entry by seven labels and a seventh shrank it by one; none of the seven has
    # moved the group the built frame answers. The claim the six pin is now two-sided: the
    # queue's largest entry grows where the built class is not, and it shrinks there too.
    # 23 -> 22 with #499, the entry's third fall -- and the six `PlugInFrame` labels this
    # test is about are unmoved for the **eighth** time running. Six landings grew the entry
    # by seven labels and two have now shrunk it by one each; none of the eight has moved the
    # group the built frame answers, and the one that came closest is this one, which built
    # the *sibling* of that frame.
    # 22 -> 20 with #528, the entry's fourth fall -- and the six `PlugInFrame` labels this
    # test is about are unmoved for the **ninth** time running. Six landings grew the entry by
    # seven labels and three have now shrunk it, by one, one and two; none of the nine has
    # moved the group the built frame answers. This one is the furthest from it yet: it built
    # no window class at all, only the file halves of two that were already here.
    # 20 -> 19 with #537, the entry's fifth fall — **and the streak of nine ends.** The
    # label that leaves is `ROI Manager...`, one of the six this test is about, so the
    # group the built frame answers goes 6 -> 5 for the first time since #406 built it.
    # Nine landings moved this entry without touching that group; the tenth is the one
    # that wrote 2,987 lines' worth of *contents* below a `super(title)` the frame had
    # already made, which is exactly the thing the docstring below says a frame is not.
    # 19 -> 17 with #535, the entry's sixth fall — **and the group the built frame answers
    # moves for the second landing running**, 5 -> 4, so #537 ended a streak of nine and did
    # not start a new one. `Commands...` is one of the six this test is about and leaves with
    # `Channels Tool...`, which is in the *sibling* group, so one ticket moves both frames'
    # groups by one each. That is the first time either group has fallen on a commit that
    # built no window class, and the reason is the one `WINDOW_CLASSES` records: by #537 the
    # classes under this entry existed and what was left was bodies.
    # 16 -> 13 with #554, the entry's eighth fall and the first where **three** labels
    # leave at once. None of the three is one of the six this test is about and none is in
    # the sibling group either: `ij.plugin.frame.ContrastAdjuster` is a `PlugInDialog`
    # subclass of its own, so the streak the two entries above broke and restarted is
    # untouched by the largest fall this entry has had. What that says about the six is the
    # strongest form of the claim yet — the queue's largest entry can lose a fifth of itself
    # on one commit without the built frame's group moving at all.
    # 12 -> 13 with #586, the entry's first rise — `Interactive Interpreter...` returning
    # from `ij.macro.Interpreter`, as the assertion below says. None of the six this test is
    # about moves, and the sibling group does not either: a label coming back to an entry
    # through a window class that was already on the list adds a row and no class.
    # 13 -> 12 with #588, the entry's tenth fall and the fourth consecutive body.
    # `Curve Fitting...` is one of the six this test is about, so the sibling group does
    # not move and `PlugInFrame`'s does: 3 -> 2.
    # 12 -> 11 with #597, the entry's eleventh fall and the fifth consecutive body.
    # `Record...` is one of the six this test is about, so the sibling group does not move
    # and `PlugInFrame`'s does: 2 -> 1. The one left is `Monitor Memory...`, and what keeps
    # it is not a window class at all — `MemoryMonitor.java:64-70` is a `while (!done)` loop
    # the click never returns from — so this entry's `PlugInFrame` group is now a single
    # label whose obstacle is *below* its constructor rather than at it, which is the first
    # time that has been true of this group.
    # **11 -> 10 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, and the label that leaves is
    # `Interactive Interpreter...` off `ij.plugin.frame.Editor`'s group, emptying it
    # for the second time -- #528 emptied it and #586 put this label back. The
    # `PlugInFrame` group's single remaining label is unmoved, which is this test's
    # standing claim: a landing that empties another window class's group frees
    # nothing here.
    # **10 -> 9 with [#623](https://github.com/aseeber/PyFiji/issues/623)**: `Fonts...`
    # leaves and the `PlugInFrame` group is again unmoved -- and this one is the standing
    # claim's strongest instance, because the departing label belonged to **no** window
    # class at all. The nine that stay still name seven, so a label leaving the entry and
    # the entry's class vocabulary are now provably independent in both directions.
    # **9 -> 7 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, two labels, and
    # the `PlugInFrame` group's single remaining label is unmoved for a **third** consecutive
    # landing. This one tests the standing claim from the other side: #623's departure
    # belonged to no window class, and these two belong to a class of their own
    # (`ControlPanel`'s `TreePanel`) whose group this landing removed outright. So a landing
    # can empty a window class's group, free a label, re-file another, and still move nothing
    # under `PlugInFrame` — which is as independent as the two can be shown to be.
    # **7 -> 6 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, and the label is
    # `Monitor Memory...` — **the `PlugInFrame` group's last one**, unmoved for the three
    # landings above and gone now. So the group this test is named for is empty, and the
    # sentence #597 wrote about its last member turns out to have been the whole account of
    # why: *"what keeps it is not a window class at all."* It was kept by three things and
    # not one of them was a frame — a rasteriser's one unmeasured rounding case, a thread
    # ADR 0009 had to rule on, and a preferences file ADR 0011 forbade until ADR 0022.
    #
    # The standing claim survives its own exhaustion. For eleven landings this test asserted
    # that a label leaving the entry moves nothing under `PlugInFrame`; the one landing that
    # finally moved the `PlugInFrame` group did so by paying none of the mechanisms the
    # group is named for. The six that stay name five window classes, and the class that
    # gave this entry its name is no longer one of them.
    # **6 -> 5 with Batch 5 (`B5-6`)**: `Image > Show Info...` ran (`Text Window` remains with the other four).
    # **5 -> 1 with Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran, leaving `Threads` alone.
    # **1 -> 0 with PR #660 (#652)**: `Threads` ran, emptying `still`.
    assert len(still) == 0
    assert "Monitor Memory..." not in still, "#657, and the PlugInFrame group's last label"
    assert "Control Panel..." not in still, "#631, by running"
    assert "Open as Panel" not in still, "#631, by re-filing onto a preference write"
    assert "Text..." not in still and "Text File... " not in still, "#528"
    assert "ROI Manager..." not in still, "#537"
    assert "Commands..." not in still, "#535"
    assert "Channels Tool..." not in still, "#535"
    assert "Synchronize Windows" not in still, "#547"
    assert "Brightness/Contrast..." not in still, "#554"
    assert "Window/Level..." not in still, "#554"
    assert "Color Balance..." not in still, "#554"
    assert "Threshold..." not in still, "#555"
    assert "Record..." not in still, "#597"
    # #483's arrival is a *departure*, and it is the entry's first. Named here beside the
    # four `ij.text.TextWindow` labels that stayed, because the four are the finding --
    # see `WINDOW_CLASSES`.
    assert "List Shortcuts" not in still
    # **#528 freed the other two**, so the four this line named are two. They are the two whose
    # sentences say paying the window would not make the row faithful; the two that left are
    # the two that named something past it.
    # **Batch 5 (`B5-6`) freed `Show Info...`, and PR #660 (`#652`) freed `Threads`.**
    assert "Threads" not in still
    # #356's arrival was `Editor`'s ninth and #495 landed it, so the assertion inverts: the
    # row runs and names no mechanism at all. Kept as the negative for the reason the positive
    # was written -- a group's arrivals and departures should both be readable by name here.
    assert "Edit..." not in still
    # #319's arrival, freed by Batch 5 (`B5-6`).
    assert "Show Info..." not in still
    # The row this ticket freed is the only member of #316's four, and it is gone from the
    # list -- which is the same fact `test_the_queues_largest_entry_falls_by_exactly_one_label`
    # asserts by arithmetic, read here by name.
    assert LINE_WIDTH not in still

    # One sentence, **at least** one window class, and exactly one sentence naming two: the
    # groups cover the entry, which is what makes "seven mechanisms under one name" a
    # measurement rather than a way of counting. It was a partition until #333 -- see
    # `TWO_WINDOWS` for the label that ended that and why it is not a vague sentence.
    grouped, doubled = {}, []
    for label in still:
        named = [klass for klass, _ in WINDOW_CLASSES if klass in live[label]]
        assert named, (label, "names none of the seven window classes")
        if len(named) > 1:
            doubled.append((label, tuple(sorted(named))))
        for klass in named:
            grouped.setdefault(klass, []).append(label)
    assert doubled == ([] if TWO_WINDOWS is None else [TWO_WINDOWS]), doubled
    assert {klass: len(labels) for klass, labels in grouped.items()} == dict(WINDOW_CLASSES)
    # 31 labels, 32 memberships -- the one-label difference is still `TWO_WINDOWS` and
    # nothing else, which #483 is the sharpest test of yet: the label it did **not** free out
    # of the `ij.text.TextWindow` group is the one that names two classes, so the exemption
    # survives the first fall the entry has had.
    # 23 labels, 24 memberships -- the one-label difference is still `TWO_WINDOWS` and nothing
    # else, which #495 is the sharpest test of yet: the label it did **not** free out of the
    # `Editor` group is the one that names two classes, exactly as #483's landing left the one
    # it did not free out of the `TextWindow` group. The same label, both times.
    # 22 labels, 23 memberships -- `TWO_WINDOWS` for the third landing running, and #499 is
    # the first of the three that could not have moved it: the label it freed is in neither of
    # the two groups `Text...` names.
    # 20 labels, 20 memberships -- **the groups partition the entry again**, for the first
    # time since #333 put `Text...` in two of them. #528 freed that label, so the exemption
    # `TWO_WINDOWS` carried is `None` and the `+ 1` that stood here for eleven landings is
    # gone. Read with the three entries above: the one-label difference survived #483, #495
    # and #499 because each of them freed a label out of a group `Text...` was *also* in or
    # out of one it was not, and it ends here because the ticket that paid it paid the
    # methods under both of its classes at once.
    # 19 labels, 19 memberships -- the partition holds a second landing, and #537 is the
    # first to take a label out of `PlugInFrame`'s own group since that class was built.
    # 17 labels, 17 memberships -- the partition holds a third landing, and #535 is the first
    # to take a label out of **both** sibling groups on one commit.
    # 16 labels, 16 memberships -- the partition holds a fourth landing, and #547 is the
    # first to take a label out of `PlugInFrame`'s group while leaving every sibling
    # group flat, which is what a one-row ticket looks like in this table.
    # 13 labels, 13 memberships -- the partition holds a fifth landing, and #554 is the
    # first to take **three** labels out of one group, which is the hardest case for it:
    # a three-row class is one `MENU_ROWS` edit and three memberships, so a table keyed on
    # classes rather than on labels would have moved by one and the partition would have
    # gone two short without any sentence being wrong.
    # 12 labels, 12 memberships -- the partition holds a sixth landing, and #555 is the
    # first where a group leaves the table altogether. The partition is what makes that
    # visible: a table keyed on classes that ever appeared would still carry a sixth row at
    # zero and the sum would be right either way, so the removal is readable only because
    # the right-hand side is derived from the surviving sentences.
    # 11 labels, 11 memberships -- the partition holds a seventh landing, and #597 is the
    # first where the surviving member of a group is one whose obstacle is not the thing the
    # group is named for: `Monitor Memory...` waits on a loop, not on a window.
    # **11 -> 10 with [#607](https://github.com/aseeber/PyFiji/issues/607)**, and the class that loses the label is
    # `ij.plugin.frame.Editor`, whose group empties for the **second** time -- #528
    # emptied it, #586 put `Interactive Interpreter...` back, and [#607](https://github.com/aseeber/PyFiji/issues/607) empties it
    # again. So `WINDOW_CLASSES` is seven classes over ten labels and one of the seven
    # now contributes zero, which this sum has not had before.
    # **10 -> 9 with [#623](https://github.com/aseeber/PyFiji/issues/623)** and **9 -> 7 with
    # [#631](https://github.com/aseeber/PyFiji/issues/631)**. #631 takes two labels and one
    # whole key, so `WINDOW_CLASSES` is **six** classes over seven labels — the second
    # removal this table has had and the first where the removed group's two labels left by
    # different routes (one ran, one re-filed). The partition still holds, which is the only
    # thing this sum can say and is what makes the removal readable at all.
    # **7 -> 6 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, one label and one
    # whole key, so `WINDOW_CLASSES` is **five** classes over six labels. The third removal
    # this table has had and the first where the removed group is the one the table was
    # written to measure: #406 predicted `PlugInFrame` was the mechanism for most of the 25
    # and it is now the mechanism for none of the 6. The partition still holds, which is the
    # only thing this sum can say.
    # **6 -> 5 with Batch 5 (`B5-6`)**: `Show Info...` ran, leaving five classes over five labels.
    # **5 -> 1 with Batch 11 (`B11-1`)**: `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran, leaving `Threads` (`ij.text.TextWindow`) alone.
    # **1 -> 0 with PR #660 (#652)**: `Threads` ran, emptying `WINDOW_CLASSES` and `still`.
    assert sum(n for _, n in WINDOW_CLASSES) == len(still) == 0
    assert "ij.plugin.frame." + "PlugInFrame" not in dict(WINDOW_CLASSES), (
        "the frame this ticket built answered six of the entry until #537, #535, #547, "
        "#588, #597 and #657 built six of their contents -- #406's body said most, and the "
        "honest reading is that it was six of twenty-five and is now none of six")
    # PR #660 (#652): `Threads` ran, leaving no live non-image top-level window refusals.
    assert WINDOW_CLASSES == ()
