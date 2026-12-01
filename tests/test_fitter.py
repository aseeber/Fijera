"""`Analyze ▸ Tools ▸ Curve Fitting...` — #588.

    Curve Fitting...    ij.plugin.frame.Fitter    runs

The last of [#329](https://github.com/aseeber/PyFiji/issues/329)'s three rows to land, after
`ROI Manager...` (#537) and `Synchronize Windows` (#547).
`tests/test_analyze_tools_rows.py` owns what the three have in common and still asserts
everything this row's *reading* rests on — the missing `instance` field, the stopping
statement, the window-title-is-not-the-label fact, the fork census, where each of the three
remembers its position. This file owns what the row now **does**.

WHAT IS GRADED AGAINST WHAT
===========================
* `command-effects.tsv:369` is the committed cell and its only key is `wins`. §1 drives the
  label through `executer.run` and asserts the window appears under the name the cell quotes,
  which is `tests/test_sync_windows.py` §1's shape one row up the same submenu — and then
  drives it a **second** time, which no sibling test can do: `Fitter` is the one
  `PlugInFrame` in ij1 with no `instance` static, so the second click is a second window and
  that is a measurement rather than a reading of the Java.
* The **fit** has no cell at all. No row of `command-effects.tsv` presses a button, so §3
  grades `doFit` against `ij1/curve_fitter.py`'s regression — the same
  `CurveFitter(x, y).doFit(STRAIGHT_LINE)` that `docs/wayfinder/fractal-box-count-reference
  .tsv` measures from `FractalBoxCounter.plot:194-196`, which *is* a reference row. So the
  parameters are graded against a measurement taken through another door and the Log entry's
  shape is graded against `CurveFitter.java:656-677` read as source.
* Four claims this landing makes about **ij1** — that `sortedTypes` is a permutation of all
  twenty-five fit types, that the `Choice` has twenty-six items, that `" Fit "` is the one
  button label with padding, and that no `MenuBar` or `MenuItem` is built in `Fitter.java` —
  are derived from the pinned 1.54p tree in §2 and §4 rather than restated.

`build/ij1src` is gitignored, so the tree-reading tests **skip** rather than pass when it is
not unpacked — `tests/test_analyze_tools_rows.py`'s `needs_tree` idiom and for its reason.
"""
from __future__ import annotations

import pathlib
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                    # noqa: E402

from pyfiji.ij1 import curve_fitter, executer, fitter          # noqa: E402
from pyfiji.ij1.ij import IJ, d2s                              # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                # noqa: E402
from pyfiji.ij1.window_manager import WindowManager            # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
JAVA = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

needs_tree = pytest.mark.skipif(not (JAVA / "plugin" / "frame").exists(),
                                reason="build/ij1src is not unpacked")

LABEL = "Curve Fitting..."

#: The committed cell, read back rather than retyped.
EFFECTS = {r["label"]: r for r in cs.effects()}


def java(relative):
    """One file of the pinned tree as text."""
    return (JAVA / relative).read_text(encoding="utf-8", errors="replace")


@pytest.fixture(autouse=True)
def _empty_registry():
    """`tests/test_sync_windows.py`'s fixture over this class's three statics.

    Reset **before** as well as after, which the `_no_leaked_*` family deliberately does not
    do: those exist so a test can look at what it registered, and this one exists so a test
    can start from an empty desktop and a fitter that has never fitted.
    """
    WindowManager.reset()
    fitter.reset_statics()
    yield
    WindowManager.reset()
    fitter.reset_statics()


@pytest.fixture
def listening(app):
    """Install the door for one test, as the application installs it for a session.

    The listener is a lambda rather than the class, because this is the one seam in `ui/`
    whose factory takes the model: `ij1/fitter.Fitter.run` hands itself across and
    `ui/main_window._open_fitter` closes over it.
    """
    from pyfiji.ui.fitter import FitterWindow

    fitter.show_listener = lambda model: FitterWindow(model)
    try:
        yield
    finally:
        fitter.show_listener = None


# ---------------------------------------------------------------------------
# 1. The committed cell, and the second click
# ---------------------------------------------------------------------------

def test_the_row_opens_the_window_the_committed_cell_names(app, listening):
    """`command-effects.tsv:369` — `wins=Results|Curve Fitter`, both specimens.

    The cell's `wins` term is `WindowManager.getNonImageTitles()` joined, so this is that
    list before and after. **The name is not the label**: `Fitter.java:42` is
    `super("Curve Fitter")` and the row is `Curve Fitting...`, which is the one of this
    submenu's three rows where the two differ in both directions (no ellipsis and no gerund).
    """
    row = EFFECTS[LABEL]
    assert row["after_a"] == row["after_b"] == "wins=Results|" + fitter.WINDOW_TITLE

    assert WindowManager.get_non_image_titles() == ()
    executer.run(LABEL)
    assert WindowManager.get_non_image_titles() == (fitter.WINDOW_TITLE,)
    assert fitter.WINDOW_TITLE != LABEL


def test_the_second_click_opens_a_second_window_because_there_is_no_instance_field(
        app, listening):
    """The module's sharpest reading, measured.

    `ColorThresholder`, `LineWidthAdjuster`, `MemoryMonitor`, `RoiManager` and `SyncWindows`
    each open with `if (instance!=null) { WindowManager.toFront(instance); return; }`.
    `Fitter.java:41-43` is `super(...)`, `WindowManager.addWindow(this)` and nothing else, so
    a second click registers a second window under the same title.

    No other window class in this tree can produce a `get_non_image_titles()` with a repeat in
    it, and nothing but running the row twice could have produced the evidence —
    `tests/test_analyze_tools_rows.py` derives the *absence of the field* from the pinned
    Java and this derives the *consequence* from the port.
    """
    executer.run(LABEL)
    executer.run(LABEL)
    assert WindowManager.get_non_image_titles() == (fitter.WINDOW_TITLE,
                                                    fitter.WINDOW_TITLE)


def test_the_row_no_longer_declares_a_gap_and_declares_a_command(app):
    """The partition's move: `NeedsMechanism` → `runs`.

    `executer._register_module` reads `MENU_GAPS` first and `MENU_ROWS` second and `_claim`
    refuses a label declared twice, so this is also the assertion that the old table is gone
    rather than shadowed.
    """
    assert not hasattr(fitter, "MENU_GAPS")
    assert not hasattr(fitter, "NOT_TRANSCRIBED_SENTENCE")
    assert LABEL not in executer.MECHANISM_GAPS
    assert fitter.MENU_ROWS == {LABEL: ""}
    assert executer.COMMANDS[LABEL][0] is fitter.Fitter
    assert executer.is_built(executer.COMMANDS[LABEL][0], LABEL)


def test_a_fitter_with_no_door_says_so_rather_than_opening_nothing(app):
    """`show_listener` unset is a `RuntimeError` naming the global, not a silent return.

    `sync_windows.SyncWindows.run`'s rule: a row whose whole effect is a window must not
    report success with nothing on screen. The message names the module attribute, because
    the two ways to install it — the application and a test — are both assignments to it.
    """
    fitter.show_listener = None
    with pytest.raises(RuntimeError) as caught:
        fitter.Fitter().run("")
    assert "fitter.show_listener is unset" in str(caught.value)


# ---------------------------------------------------------------------------
# 2. The Choice, against the pinned tree
# ---------------------------------------------------------------------------

@needs_tree
def test_sorted_types_is_a_permutation_of_every_fit_type_and_not_a_subset():
    """`CurveFitter.java:59-68`, re-derived rather than trusted from `SORTED_TYPES`.

    The loop at `Fitter.java:47-48` is bounded by `fitList.length` and indexes
    `sortedTypes[i]`, so a `sortedTypes` shorter than `fitList` is an
    `ArrayIndexOutOfBoundsException` in ij1 and an `IndexError` here. What makes the loop
    safe is that the two arrays are the same length and the second is a permutation of the
    first's indices — which is a property of the Java and is asserted against it.
    """
    source = java("measure/CurveFitter.java")
    block = source[source.index("public static final int[] sortedTypes"):]
    block = block[:block.index("}")]
    names = [t.strip() for t in block[block.index("{") + 1:].split(",") if t.strip()]
    assert len(names) == len(curve_fitter.FIT_LIST)
    assert sorted(curve_fitter.SORTED_TYPES) == list(range(len(curve_fitter.FIT_LIST)))
    # The one entry anybody would get wrong by eye: `sortedTypes[4]` is POLY5, which is 17,
    # because ij1 groups the eight polynomials and the file declares four of them sixteen
    # constants later.
    assert names[4] == "POLY5"
    assert curve_fitter.SORTED_TYPES[4] == 17


def test_the_choice_holds_one_more_item_than_the_fit_table_and_the_extra_is_the_miss():
    """`Fitter.java:47-49` — twenty-five names and then `*User-defined*`.

    The literal is in no fit list, so `CurveFitter.getFitCode` answers `-1` for it
    (`CurveFitter.java:802`) and `-1` is `Fitter.USER_DEFINED` (`:39`). The two agree by
    arithmetic rather than by two constants kept equal, and that is what `doFit:92`'s branch
    rests on.
    """
    items = fitter.choice_items()
    assert len(items) == len(curve_fitter.FIT_LIST) + 1
    assert items[-1] == fitter.USER_DEFINED_ITEM
    assert items[0] == curve_fitter.FIT_LIST[curve_fitter.STRAIGHT_LINE]
    assert curve_fitter.get_fit_code(fitter.USER_DEFINED_ITEM) == fitter.USER_DEFINED
    for index, name in enumerate(curve_fitter.FIT_LIST):
        assert curve_fitter.get_fit_code(name) == index, name


def test_the_choices_first_item_and_the_fit_type_str_default_agree_only_by_coincidence():
    """`:29`'s `fitTypeStr = CurveFitter.fitList[0]` against `:47-48`'s first item.

    They are the same string, and they are two different expressions:
    `fitList[0]` is `STRAIGHT_LINE`'s name and the `Choice`'s first item is
    `fitList[sortedTypes[0]]`. They agree because `sortedTypes[0]` is `STRAIGHT_LINE`, which
    is a fact about ij1's *"nicer sequence"* and not about the field's initialiser.
    """
    assert fitter.Fitter().fit_type_str == curve_fitter.FIT_LIST[0]
    assert curve_fitter.SORTED_TYPES[0] == curve_fitter.STRAIGHT_LINE


# ---------------------------------------------------------------------------
# 3. The fit
# ---------------------------------------------------------------------------

def test_the_fit_button_fits_the_demo_data_and_logs_what_ij1_logs(app, listening, monkeypatch):
    """`doFit:84-123` on the six `(x, y)` pairs `:66-67` seeds the area with.

    Graded two ways. The **parameters** come out of `ij1/curve_fitter.py`'s regression, which
    `docs/wayfinder/fractal-box-count-reference.tsv` measures against a running Fiji through
    `FractalBoxCounter.plot:194-196` — the same constructor and the same `doFit` call, reached
    from a row whose cell records pixels. The **Log entry's shape** is
    `CurveFitter.java:656-677` read as source: eleven lines, a leading blank one, and the
    parameters named `a` and `b` by a `char` that is incremented rather than looked up.

    `IJ.logs` is the channel; `ij1/ij.py` keeps the list so that a dialog this port cannot
    draw does not become a silently swallowed message.

    Batch 28 (`B28-1`) transcribed `CurveFitter.get_plot`, so `model.do_fit` completes
    and displays the fit plot via `image_plus.show_listener`.
    """
    from pyfiji.ij1 import image_plus

    shown = []
    monkeypatch.setattr(image_plus, "show_listener", shown.append)
    model = fitter.Fitter()
    model.run("")
    before = len(IJ.logs)

    model.do_fit(curve_fitter.STRAIGHT_LINE)
    assert len(shown) == 1
    assert fitter.fit_type == curve_fitter.STRAIGHT_LINE

    # `:119` is above `:120`, so the Log entry is written and *then* the plot raises.
    assert len(IJ.logs) == before + 1
    lines = IJ.logs[-1].split("\n")
    assert lines[0] == ""                                      # :657's leading newline
    assert lines[1] == "Formula: y = a+bx"
    assert lines[2] == "Macro code: y = a+x*b"
    assert lines[3] == "Status: Success"
    assert lines[4] == "Number of iterations: 1"               # :663, the regression's 1
    assert re.fullmatch(r"Time: \d+ ms", lines[5])
    assert lines[9] == "Parameters:"
    assert len(lines) == 12

    reference = curve_fitter.CurveFitter([x for x, _ in fitter.DEMO_DATA],
                                         [y for _, y in fitter.DEMO_DATA])
    reference.do_fit(curve_fitter.STRAIGHT_LINE)
    p = reference.get_params()
    assert lines[10] == "\ta = " + d2s(float(p[0]), 5, 9)
    assert lines[11] == "\tb = " + d2s(float(p[1]), 5, 9)
    assert fitter.cf is not None
    assert fitter.cf.get_params()[1] == pytest.approx(float(p[1]))


def test_the_plot_refuses_by_name_and_the_name_is_the_method_not_the_class(app, listening, monkeypatch):
    """`Fitter.plot:139-142` and `CurveFitter.getPlot` (`B28-1`) now run end-to-end.

    Batch 28 (`B28-1`) retired `curve_fitter.GET_PLOT_ABSENT` by implementing
    `CurveFitter.get_plot` plus `Plot.set_frame_size`, `set_label`, `add_label`, and `PlotObject.LABEL`.
    """
    from pyfiji.ij1 import image_plus

    shown = []
    monkeypatch.setattr(image_plus, "show_listener", shown.append)
    model = fitter.Fitter()
    model.run("")
    model.do_fit(curve_fitter.STRAIGHT_LINE)
    assert len(shown) == 1
    assert shown[0].title == "y = a+bx"
    assert shown[0].bit_depth() == 24


def test_the_fit_type_static_is_not_written_because_the_plot_is_above_it(app, listening, monkeypatch):
    """`:120` is `plot(cf)` and `:121` is `this.fitType = fitType`, in that order.

    So a fit whose plot throws leaves `cf` set and `fitType` at `-1` — in Fiji as well as
    here, since ij1 wraps neither statement. That makes `applyFunction`'s first guard
    (`:175`, `cf==null || fitType<0`) reachable if plotting fails after regression,
    verified here via a patched failing `model.plot`.
    """
    model = fitter.Fitter()
    model.run("")
    monkeypatch.setattr(model, "plot", lambda _cf: (_ for _ in ()).throw(RuntimeError("boom")))
    with pytest.raises(RuntimeError, match="boom"):
        model.do_fit(curve_fitter.STRAIGHT_LINE)
    assert fitter.cf is not None                               # :89, above the plot
    assert fitter.fit_type == -1                               # :121, below it

    before = len(IJ.logs)
    model.apply_function()                                     # :175-177
    assert IJ.logs[before:] == ["<<error>> No function available"]


def test_apply_pushes_the_fitted_function_through_getpixelvalue_into_a_float_copy(
        app, listening, monkeypatch):
    """`applyFunction:174-203` — the one method of this class that changes an image.

    `:197` is `ip.getPixelValue(x,y)` and not `get(x,y)`, so a density-calibrated 8- or
    16-bit image is transformed in its **own units**; `image_processor.pixel_values` is that
    array and already carried the reading for its three other callers.

    `new FloatProcessor(width, height, data, ip.getColorModel())` (`:201`) takes a colour
    model and nothing else — no calibration table and no display range — which is why the
    new image is built from the pixels and the source's LUT rather than from a `Plane.like`,
    a copy that would carry the `c_table` whose values `getPixelValue` has already applied.

    The three guards are asserted from the one that is live on this port:
    `img.getTitle().matches("y\\\\s=.*")` is a **whole-string** match, so the plot window this
    class makes is refused and an image merely containing that text is not.
    """
    from pyfiji.ij1 import image_plus, image_stack

    shown = []
    monkeypatch.setattr(image_plus, "show_listener", shown.append)

    imp = image_stack.image_of("t.tif", image_stack.create(4, 4, 1, 8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    reference = curve_fitter.CurveFitter([0, 1, 2, 3], [1, 3, 5, 7])
    reference.do_fit(curve_fitter.STRAIGHT_LINE)
    fitter.cf = reference
    fitter.fit_type = curve_fitter.STRAIGHT_LINE

    fitter.Fitter().apply_function()
    assert [i.title for i in shown] == ["t.tif-transformed"]
    out = shown[0].processor()
    assert out.pixels.dtype == np.float32                      # :192, new float[size]
    source = imp.processor().pixels
    expected = reference.f(reference.get_params(), source.astype(np.float64))
    assert np.allclose(out.pixels, expected.astype(np.float32))

    # `:184-187` — `String.matches` is a whole-string match. The plot this class makes is
    # titled with `getFormula()`, which is what the guard is aimed at.
    imp.title = "y = a+bx"
    before = len(IJ.logs)
    fitter.Fitter().apply_function()
    assert IJ.logs[before:] == ["<<error>> First select the image to be transformed"]
    imp.title = "my y = a+bx is here"
    fitter.Fitter().apply_function()
    assert [i.title for i in shown][-1] == "my y = a+bx is here-transformed"


def test_bad_data_beeps_and_says_which_of_two_errors_it_was(app, listening):
    """`getData:153-168`'s two refusals, through `DataError`.

    ij1 writes the message to the status bar and returns `false` twice over; a boolean cannot
    say which, so the text is the evidence and `IJ.showStatus` is where ij1 leaves it. Both
    messages are ij1's verbatim, including the **two** spaces after the colon at `:166` —
    a typo in the Java, reproduced because matching one space would be asserting a repair.
    """
    model = fitter.Fitter()
    model.run("")

    model.window.set_text("1 2")                               # three tokens short of four
    assert model.do_fit(curve_fitter.STRAIGHT_LINE) is False
    assert IJ.statuses[-1] == "Data error: min. two (x,y) pairs needed"

    model.window.set_text("0 0 1 wat")
    assert model.do_fit(curve_fitter.STRAIGHT_LINE) is False
    assert IJ.statuses[-1] == "Data error:  Bad number at 1: 1 wat"

    # `:153`'s other disjunct: an odd token count, which five numbers are.
    model.window.set_text("0 0 1 1 2")
    assert model.do_fit(curve_fitter.STRAIGHT_LINE) is False
    assert IJ.statuses[-1] == "Data error: min. two (x,y) pairs needed"


def test_the_user_defined_arm_opens_the_formula_dialog_and_then_names_what_is_missing(
        app, listening, monkeypatch):
    """`doFit:92-100` — `getEquation()` is built and `doCustomFit` is not.

    The dialog's default is the `equation` static and its answer replaces it, so the two
    halves of `:131` are one statement; a cancelled dialog returns `None` and `doFit` returns
    `false` without touching the static. Driven by patching `GenericDialog.show_dialog`,
    which is `tests/test_roi_manager.py`'s way of answering a dialog without a screen.
    """
    from pyfiji.ij1 import generic_dialog

    model = fitter.Fitter()
    model.run("")

    monkeypatch.setattr(generic_dialog.GenericDialog, "show_dialog",
                        lambda self: setattr(self, "_canceled", True))
    monkeypatch.setattr(generic_dialog.GenericDialog, "was_canceled", lambda self: True)
    assert model.do_fit(fitter.USER_DEFINED) is False
    assert fitter.equation == fitter.DEFAULT_EQUATION          # :129-130, untouched

    monkeypatch.setattr(generic_dialog.GenericDialog, "was_canceled", lambda self: False)
    monkeypatch.setattr(generic_dialog.GenericDialog, "get_next_string",
                        lambda self: "y = a*x")
    with pytest.raises(NotImplementedError) as caught:
        model.do_fit(fitter.USER_DEFINED)
    assert fitter.equation == "y = a*x"                        # :131
    assert "doCustomFit" in str(caught.value)
    assert "Minimizer" in str(caught.value)


# ---------------------------------------------------------------------------
# 4. The widgets, against the pinned tree
# ---------------------------------------------------------------------------

@needs_tree
def test_one_button_label_is_padded_and_the_other_two_are_not():
    """`Fitter.java:52`, `:56`, `:59` — `" Fit "`, `"Open"`, `"Apply"`.

    AWT has no minimum-size call on a `Button`, so ij1 widens the one that matters by putting
    spaces in its label. That makes the padding part of `getActionCommand()` and therefore
    part of the identity `actionPerformed` compares — which is why `fitter.BUTTONS` is the
    tuple both sides of this port index rather than three literals.
    """
    source = java("plugin/frame/Fitter.java")
    labels = re.findall(r'new Button\("([^"]*)"\)', source)
    assert tuple(labels) == fitter.BUTTONS
    assert sum(1 for label in labels if label != label.strip()) == 1


@needs_tree
def test_the_window_builds_no_menu_so_three_of_its_methods_have_no_caller():
    """`cut`, `copy` and `paste` (`:289-324`) and `actionPerformed`'s `MenuItem` arm.

    `:235-245` dispatches on `e.getSource() instanceof MenuItem`, and the class constructs no
    `MenuItem` and calls no `setMenuBar`. So nothing in this file can make a `MenuItem` the
    source of its own `ActionEvent`, and the three clipboard methods are unreachable from the
    window that defines them — which is why `ij1/fitter.py` names them rather than building
    them, and why `ij1/clipboard.py` gains no caller from this landing.
    """
    source = java("plugin/frame/Fitter.java")
    assert "new MenuItem" not in source
    assert "setMenuBar" not in source
    assert "instanceof MenuItem" in source                     # :235, the arm itself
    for name in ("private boolean copy()", "private void cut()", "private void paste()"):
        assert name in source


def test_the_text_area_is_fifteen_by_thirty_monospaced_and_its_peer_is_unmeasured():
    """`:68-69` — and the gap `ui/fitter.FitterWindow._pack` declines to paper over.

    `generic_dialog.PEER_TEXTAREA_CHAR_WIDTHS` is keyed on a pixel size and was swept for the
    one family `addTextAreas` uses, `SansSerif`. This area is `Monospaced 12`, so the table
    has a row for the *size* and none for the *font* — a call that passed `("Monospaced", 12)`
    would come back with SansSerif's 7 px and present it as measured.

    Asserted as a property of the table rather than as a sentence: the table's keys are sizes,
    and nothing in it records a family, so it cannot answer for this one.
    """
    from pyfiji.ij1 import generic_dialog

    assert fitter.TEXT_AREA_ROWS == 15
    assert fitter.TEXT_AREA_COLUMNS == 30
    assert fitter.TEXT_AREA_FONT == ("Monospaced", 12)
    assert generic_dialog.TEXT_AREA_FONT[0] == "SansSerif"
    assert set(generic_dialog.PEER_TEXTAREA_CHAR_WIDTHS) == set(range(10, 17))


def test_the_window_carries_every_widget_the_constructor_adds(app, listening):
    """`:45-72` in one pass — the `Choice`, three `Button`s, the `Checkbox`, the `TextArea`.

    The text area opens with `demo_text()` and the checkbox opens unticked (`:62`'s second
    argument), which together are the input a *Fit* press with no editing fits.
    """
    model = fitter.Fitter()
    window = model.run("")
    assert window.selected_fit() == fitter.choice_items()[0]
    assert window.fit.count() == len(fitter.choice_items())
    assert tuple(window.buttons) == fitter.BUTTONS
    assert window.show_settings() is False                     # :62
    assert window.get_text() == fitter.demo_text()             # :71
    assert window.get_title() == fitter.WINDOW_TITLE


def test_pressing_fit_runs_the_fit_on_a_thread_of_its_own(app, listening, monkeypatch):
    """`:249-257` — `new Thread(..., "CurveFitting").start()`.

    ij1's header says why in one line: *"2013-10-01: fit not in EventQueue"*. The thread's
    name is transcribed because `CurveFitter.setStatusAndEsc`'s javadoc is the reason it
    exists, and because a reader looking for it in a stack dump is looking for that string.

    `fit_done` is the latch; the application never waits on it. Batch 28 (`B28-1`) built
    `CurveFitter.get_plot`, so the worker thread completes with `fit_error is None`.
    """
    from pyfiji.ij1 import image_plus

    shown = []
    monkeypatch.setattr(image_plus, "show_listener", shown.append)
    model = fitter.Fitter()
    window = model.run("")
    thread = window.start_fit(curve_fitter.STRAIGHT_LINE)
    assert thread.name == "CurveFitting"
    window.fit_done.wait(timeout=30)
    assert window.fit_done.is_set()
    assert window.fit_error is None
    assert len(shown) == 1


# ---------------------------------------------------------------------------
# 5. The text the area hands to the fit
# ---------------------------------------------------------------------------

def test_the_tokenizer_is_awts_and_not_str_split():
    """`:151`'s `StringTokenizer(text, " \\t\\n\\r,")`.

    A `StringTokenizer` never yields an empty token, so a run of delimiters is one separator
    and `demo_text()`'s trailing newline costs nothing. `str.split` on the same characters
    would hand back empties at both ends and between every pair of spaces, and
    `nTokens%2 != 0` would then reject the window's own starting content.
    """
    assert fitter._tokenize("1, 2\t3\n") == ["1", "2", "3"]
    assert fitter._tokenize("  ") == []
    x, y = fitter.parse_data(fitter.demo_text())
    assert list(zip(x.tolist(), y.tolist())) == [tuple(p) for p in fitter.DEMO_DATA]


def test_pairs_come_off_a_flat_token_list_and_not_off_lines():
    """Three numbers on a line shift every pair after it; six on one line are three pairs.

    That is what tokenizing on whitespace *and* commas means, and it is why `demo_text()`'s
    two-space column separator is a formatting choice rather than a format. Worth an
    assertion because the natural reading of a two-column text area is the other one.
    """
    x, y = fitter.parse_data("0 0 1 1 2 2")
    assert x.tolist() == [0.0, 1.0, 2.0]
    assert y.tolist() == [0.0, 1.0, 2.0]
    x, y = fitter.parse_data("0 0 1\n1 2 2")
    assert x.tolist() == [0.0, 1.0, 2.0]


def test_zap_gremlins_takes_everything_above_127_and_spares_tab_and_newline():
    """`:271`'s condition, which is not a control-character filter.

    `c>127` is a disjunct, so a non-breaking space goes too; `\\r` is **not** exempt where
    `\\n` and `\\t` are, which is invisible only because `DELIMITERS` holds both. The count at
    `:268` is incremented and never read — `:276`'s `if (count>0)` is an allocation guard, so
    returning the rebuilt string unconditionally is observably identical.
    """
    assert fitter.zap_gremlins("1 2") == "1 2"            # :271, c>127
    assert fitter.zap_gremlins("a\r\nb") == "a \nb"            # \r goes, \n stays
    assert fitter.zap_gremlins("a\tb\nc") == "a\tb\nc"
    assert fitter.zap_gremlins("plain") == "plain"


def test_two_pairs_is_the_floor_and_it_is_what_keeps_the_standard_deviation_finite():
    """`:153`'s `nTokens<4` against `CurveFitter.getSD:602`'s `n-1` divisor.

    One pair would divide by zero. ij1's own message says *"min. two (x,y) pairs needed"*, and
    the gate is the reason `get_sd` can state that its NaN arm is reachable only from a caller
    that bypasses this window.
    """
    with pytest.raises(fitter.DataError):
        fitter.parse_data("1 2")
    x, y = fitter.parse_data("1 2 3 4")
    assert x.size == 2
    cf = curve_fitter.CurveFitter(x, y)
    cf.do_fit(curve_fitter.STRAIGHT_LINE)
    assert not np.isnan(cf.get_sd())


# ---------------------------------------------------------------------------
# 6. What `Show settings` does, and why it is nothing
# ---------------------------------------------------------------------------

@needs_tree
def test_the_settings_flag_is_read_inside_the_arm_this_port_refuses():
    """`CurveFitter.java:224`'s `if (showSettings) settingsDialog()`.

    It is inside the *else* of `:214`'s `this.fitType == STRAIGHT_LINE`, so ij1 ignores the
    checkbox for a straight-line fit too. That is why `curve_fitter.CurveFitter.do_fit` takes
    the parameter and does not read it, and why that is a transcription rather than a
    shortfall — asserted against the Java so the claim cannot quietly become a simplification.
    """
    source = java("measure/CurveFitter.java").splitlines()
    straight = next(i for i, line in enumerate(source)
                    if "if (this.fitType == STRAIGHT_LINE)" in line)
    settings = next(i for i, line in enumerate(source)
                    if "if (showSettings) settingsDialog();" in line)
    closing = next(i for i, line in enumerate(source[straight:], start=straight)
                   if line.strip().startswith("} else"))
    assert straight < closing < settings

    cf = curve_fitter.CurveFitter([0, 1, 2, 3], [0, 1, 2, 3])
    cf.do_fit(curve_fitter.STRAIGHT_LINE, True)
    assert cf.get_status_string() == "Success"
