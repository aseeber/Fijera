"""`Edit > Paste Control...`, `ij.plugin.frame.PasteController` -- #330.

The second row in this port to run on `ui/plug_in_frame.PlugInFrame`, and the smallest
complete class in the menu: 85 lines of Java, a `Label`, a fourteen-item `Choice`, and one
assignment to `ij.gui.Roi`'s paste-mode static. Findings:
`docs/wayfinder/non-image-windows.md`, addendum #330.

WHAT IS GRADED HERE, AND THE ONE THING THE REFERENCE CANNOT SEE
===============================================================
`command-effects.tsv:96` records one window gained, titled `Paste Control`, on both
specimens. That is gradeable with no screen for `test_plug_in_frame.py`'s reason -- `wins=`
is `WindowManager.getNonImageTitles()` joined by `|`, an instrument that never took a
pixel -- and section 1 asserts it.

**And it is silent about `PasteController.java:46`.** `Roi.setPasteMode(Blitter.COPY)` writes
a static no observable key in `tools/command_effects.js` reads, so a port that drew the window
and skipped the statement would produce the same green cell. Section 4 is therefore an
assertion against the *source* rather than against the reference, and it says so: the reading
is that `Roi.java:2163`'s equality guard makes that statement **dead on the first open of the
window in a session and live on every later one**, which no cell in this repository can
confirm or deny.

The frame's **pixels** are not graded, which `ui/paste_controller.py` says and #406 said
before it: ij1's window is an AWT `Frame` holding a `FlowLayout` and nothing has captured
what that comes out as. `HGAP` and `VGAP` are transcribed constants nothing yet measures.
"""
from __future__ import annotations

import ast
import pathlib
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import blitter, executer, paste_controller          # noqa: E402
from pyfiji.ij1 import roi as roi_module                           # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                        # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402
from pyfiji.ui.paste_controller import PasteControllerWindow       # noqa: E402

#: The row. No trailing space and no props key -- `Menus.java:146` hard-codes it in
#: `addMenuBar`, unlike `Line Width... ` one menu away, whose trailing blank is what keeps it
#: apart from `Edit > Options > Line Width...`.
PASTE_CONTROL = "Paste Control..."

#: The queue's largest entry, spelled in halves for `tests/test_plug_in_frame.py`'s reason:
#: `tools/prose_pins.py` and `tools/claim_audit.py` walk `git ls-files`, and a fixture holding
#: a live mechanism name whole is indistinguishable from a module declaring one.
MECHANISM = "a non-image top-level " + "window"

#: `ij.plugin.frame.PlugInFrame`, assembled at run time for `MECHANISM`'s reason. Section 6
#: reads this out of refusal sentences, which is exactly the census that has to be kept out
#: of this file's own text.
PLUG_IN_FRAME = "ij.plugin.frame." + "PlugInFrame"

EFFECTS = {r["label"]: r for r in cs.effects()}

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _clean_statics():
    """`WindowManager.reset()`, `paste_controller.instance` and `Roi.pasteMode`, around each.

    Three process-wide statics and all three are this row's: the non-image list this file both
    registers windows in and counts, the singleton that decides whether a click builds or
    raises, and the paste mode section 4 is about. A test that failed before its own teardown
    would otherwise make the next one read a mode it did not set -- which is the very
    cross-open coupling section 4 exists to measure, so leaking it here would be measuring the
    fixture.
    """
    WindowManager.reset()
    paste_controller.instance = None
    roi_module.paste_mode = blitter.COPY
    yield
    if paste_controller.instance is not None:
        paste_controller.instance.close()
    WindowManager.reset()
    paste_controller.instance = None
    roi_module.paste_mode = blitter.COPY


@pytest.fixture
def clicking():
    """`paste_controller.show_listener` installed, as `ui/main_window` installs it.

    Yields nothing: what the tests want is `executer.run(PASTE_CONTROL)` to reach a window,
    which is the door a user's click opens and the only one that exercises `run`'s two arms.
    """
    paste_controller.show_listener = lambda: PasteControllerWindow()
    try:
        yield
    finally:
        paste_controller.show_listener = None


# ===========================================================================
# 1. The committed cell
# ===========================================================================

def test_the_committed_cell_is_a_delta_and_the_delta_is_reproduced(app, clicking):
    """**`command-effects.tsv:96`, and the whole of what the reference recorded.**

    The sweep drove the row on two specimens and recorded the same two cells on each:

        after_a = after_b = wins=Results|Paste Control
        obs_a   = obs_b   = wins=Results>Results|Paste Control

    `obs` is the change and `after` is the state, so the click's whole observable is **one
    window gained, titled `Paste Control`, appended after the one that was already there**.
    The `Results` half of the precondition is an `ij.text.TextWindow`, which is a different
    group of the same mechanism and still nobody's ticket -- so the cell's *set* cannot be
    reproduced here and its *delta* can, which is what is asserted. Identical in shape to
    `tests/test_plug_in_frame.py`'s assertion for `Line Width... `, and deliberately so: two
    rows, one mechanism, one way of grading it.

    Both specimens are read rather than one, because the two agreeing is what makes this an
    invariant-tier cell rather than a measurement.
    """
    row = EFFECTS[PASTE_CONTROL]
    assert row["klass"] == "ij.plugin.frame.PasteController"
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "wins=Results|Paste Control"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|Paste Control"

    # The reference's own delta, derived from the cell rather than retyped from the docstring.
    before, after = row["obs_a"][len("wins="):].split(">")
    gained = [title for title in after.split("|") if title not in before.split("|")]
    assert gained == [paste_controller.WINDOW_TITLE]

    assert WindowManager.get_non_image_titles() == ()
    executer.run(PASTE_CONTROL)
    assert list(WindowManager.get_non_image_titles()) == gained


def test_the_cell_records_no_preference_and_this_class_has_no_location_key(app, clicking):
    """The other half of the cell, and it is an **absence with a cause in the source.**

    `Line Width... `'s cell also moved no preference, and `ij1/line_width_adjuster.py` has to
    spend a paragraph excusing that: `LineWidthAdjuster.java:17` declares `LOC_KEY` and `:158`
    writes it, so the absence is the sweep reading `IJ_Prefs.txt` before the window closed.
    **This class declares no key at all** -- `close()` is `:80-83`, two statements -- so the
    same empty cell is here an absence with nothing behind it.

    Asserted by deriving it from both files rather than by quoting the source: the module that
    has a key names it, the module that has none has no name to find.
    """
    from pyfiji.ij1 import line_width_adjuster

    assert line_width_adjuster.LOC_KEY == "line.loc"
    assert not hasattr(paste_controller, "LOC_KEY")

    row = EFFECTS[PASTE_CONTROL]
    assert "prefs=" not in row["obs_a"] and "prefs=" not in row["obs_b"]

    executer.run(PASTE_CONTROL)
    paste_controller.instance.close()
    # And closing writes nothing either, which is the statement `:80-83` does not have.
    assert not hasattr(paste_controller, "LOC_KEY")


# ===========================================================================
# 2. The window, its registration, and the two arms of a click
# ===========================================================================

def test_the_window_registers_under_its_title_and_not_under_the_rows_label(app):
    """`:17`'s `super("Paste Control")` against `Menus.java:146`'s `Paste Control...`.

    The title has no ellipsis and the label does, which is what `wins=Results|Paste Control`
    is quoting. A port that registered the label would produce a cell one character wrong and
    a window whose title bar disagreed with Fiji's.
    """
    win = PasteControllerWindow()
    assert win.get_title() == paste_controller.WINDOW_TITLE
    assert paste_controller.WINDOW_TITLE != PASTE_CONTROL
    assert WindowManager.get_window(paste_controller.WINDOW_TITLE) is win
    assert WindowManager.get_frame(paste_controller.WINDOW_TITLE) is win
    assert WindowManager.get_window(PASTE_CONTROL) is None
    assert WindowManager.get_non_image_titles() == (paste_controller.WINDOW_TITLE,)
    win.close()
    assert WindowManager.get_non_image_titles() == ()


def test_a_second_click_raises_the_window_rather_than_building_one(app, clicking):
    """`:18-21` -- `if (instance!=null) {WindowManager.toFront(instance); return;}`.

    The static is what makes the row work twice, and `:82`'s `instance = null` is what makes
    it work a third time after a close. Without the clearing a click on a shut window would
    raise a hidden widget and the row would go silent -- ADR 0018 §3's refusal and #321's bug
    on `Find Commands...`.
    """
    executer.run(PASTE_CONTROL)
    first = paste_controller.instance
    executer.run(PASTE_CONTROL)
    assert paste_controller.instance is first                      # :19-20
    assert WindowManager.get_non_image_titles() == (paste_controller.WINDOW_TITLE,)

    first.close()
    assert paste_controller.instance is None                       # :82
    executer.run(PASTE_CONTROL)
    assert paste_controller.instance is not first                  # :22-23
    assert WindowManager.get_non_image_titles() == (paste_controller.WINDOW_TITLE,)


def test_a_click_with_no_window_seam_installed_says_so_rather_than_going_silent(app):
    """`run`'s guard on `show_listener`, which is `ij1/line_width_adjuster.run`'s.

    Not a `NotTranscribed`: a missing seam is a wiring fault in `ui/main_window`, not a row
    saying it has no faithful form, and ADR 0018's three refusal classes are promises a *row*
    makes to a user. `executer.MisdeclaredRows` draws the same line one level up.

    **And through the menu it is reported rather than raised**, which is worth asserting
    rather than assuming: `Executer.run`'s `except Exception` is ij1's `catch (Throwable)`
    (`Executer.java:74-118`), and it re-raises only `NotTranscribed`. So a wiring fault takes
    ij1's exception path and lands in the Log with a traceback, where a refusal would have
    taken `report_shortfall`. Both are visible and they are visible in different places, which
    is the distinction the guard is a `RuntimeError` to make.
    """
    assert paste_controller.show_listener is None
    with pytest.raises(RuntimeError, match="show_listener is unset"):
        paste_controller.PasteController().run("")

    before = len(IJ.logs)
    executer.run(PASTE_CONTROL)                                    # Executer.java:74
    assert IJ.logs[before:] and IJ.logs[-1].startswith("Exception")
    assert "show_listener is unset" in IJ.logs[-1]
    assert paste_controller.instance is None


def test_the_row_is_registered_to_this_module_at_one_argument(app):
    """`Menus.java:146` registers a bare class name, so the argument is `""`.

    `MENU_ROWS` and not `MENU_GAPS`, which is the whole of what #330 changed in the registry,
    and **no `BUILT_LABELS`** -- `executer.ROW_DECLARATIONS` requires that only of a module
    registering more than one label, and a click runs this one.
    """
    factory, arg = executer.COMMANDS[PASTE_CONTROL]
    assert factory is paste_controller.PasteController
    assert arg == ""
    assert paste_controller.MENU_ROWS == {PASTE_CONTROL: ""}
    assert not hasattr(paste_controller, "MENU_GAPS")
    assert not hasattr(paste_controller, "BUILT_LABELS")
    assert cs.is_built(factory, PASTE_CONTROL)


# ===========================================================================
# 3. The fourteen items, and the two ij1 tables that have to agree
# ===========================================================================

def test_the_choice_offers_ij1s_fourteen_items_in_ij1s_order(app):
    """`:29-42`, and the window is seeded on `Copy` by **name** (`:43`).

    Fourteen items and fourteen `switch` labels (`:58-73`) are two tables ij1 keeps in step by
    adjacency and by nothing else. `TRANSFER_MODES` is the join written once; this asserts the
    widget half of it against the widget, so the table cannot drift from what is on screen.
    """
    win = PasteControllerWindow()
    items = [win.mode.itemText(i) for i in range(win.mode.count())]
    assert items == [item for item, _ in paste_controller.TRANSFER_MODES]
    assert len(items) == 14
    assert win.mode.currentText() == paste_controller.INITIAL_ITEM == "Copy"
    assert win.label.text() == paste_controller.TRANSFER_MODE_LABEL
    # `:27`'s leading space is ij1's own -- a `FlowLayout` gives a `Label` no inset, so the
    # gap between the window edge and the word is done in the string.
    assert paste_controller.TRANSFER_MODE_LABEL.startswith(" ")
    win.close()


def test_every_item_selects_the_blitter_constant_ij1s_switch_gives_it(app):
    """`:58-73`, all fourteen arms, driven through the widget rather than the table.

    Setting the `QComboBox`'s index is what a user does, so this measures the connection at
    `:44` as well as the mapping at `:58-73`: a handler wired to the wrong signal, or wired
    before the seed at `:43`, fails here and not in a table comparison.
    """
    win = PasteControllerWindow()
    try:
        for index, (item, constant) in enumerate(paste_controller.TRANSFER_MODES):
            win.mode.setCurrentIndex(index)
            assert win.mode.currentText() == item
            assert roi_module.get_current_paste_mode() == constant, item
    finally:
        win.close()


def test_three_of_the_fourteen_names_are_not_their_constants_name(app):
    """The reason the pairing has to be read off ij1 rather than inferred from the labels.

    *Blend* is `Blitter.AVERAGE`, *Transparent-white* is `COPY_TRANSPARENT` and
    *Transparent-zero* is `COPY_ZERO_TRANSPARENT`; the other eleven are their constant's name
    case-folded. Derived rather than listed, so a fifteenth item that broke the pattern would
    move the count.
    """
    odd = [item for item, constant in paste_controller.TRANSFER_MODES
           if item.upper().replace("-", "_") != _constant_name(constant)]
    assert sorted(odd) == ["Blend", "Transparent-white", "Transparent-zero"]


def _constant_name(value):
    """The `ij1/blitter.py` global holding `value` -- the module read as ij1's `Blitter`.

    A helper rather than a dict literal because `Blitter.java:5-50` is the authority on which
    name goes with which number and `ij1/blitter.py` transcribes it; spelling the pairs again
    here would be the second copy that goes stale.
    """
    names = [name for name, v in vars(blitter).items()
             if name.isupper() and not name.startswith("_") and v is value]
    assert len(names) == 1, (value, names)
    return names[0]


def test_this_window_is_the_only_menu_door_to_copy_transparent(app):
    """`blitter.MODES_NOT_REACHED` names two modes, and item 3 here reaches one of them.

    `blitter.MODES_NOT_REACHED` is the pair `ImageCalculator.getBlitterMode` never returns.
    That is a claim about `Image > Calculator...` and reads like a claim about the port, so
    the distinction is asserted: `COPY_TRANSPARENT` has a door and `COPY_INVERTED` has none,
    which makes it the one of the fifteen modes no menu row in this tree can select.
    """
    offered = {constant for _item, constant in paste_controller.TRANSFER_MODES}
    assert blitter.COPY_TRANSPARENT in blitter.MODES_NOT_REACHED
    assert blitter.COPY_TRANSPARENT in offered
    assert blitter.COPY_INVERTED not in offered
    assert set(blitter.MODES_NOT_REACHED) - offered == {blitter.COPY_INVERTED}


def test_the_switchs_default_arm_is_a_copy_no_choice_can_ask_for(app):
    """`:57`'s `int mode = Blitter.COPY` before the switch, and the fourteen cases below it.

    `getSelectedIndex` cannot answer outside 0..13, so the default is unreachable from the
    widget and is transcribed anyway -- it is the arm a fifteenth item would run, and ij1
    writing it means an unrecognised index is a silent `COPY` rather than an exception.
    """
    roi_module.paste_mode = blitter.MAX
    assert paste_controller.item_state_changed(14) == blitter.COPY
    assert roi_module.get_current_paste_mode() == blitter.COPY
    roi_module.paste_mode = blitter.MAX
    assert paste_controller.item_state_changed(-1) == blitter.COPY


# ===========================================================================
# 4. The one model statement, and the guard in another class that decides it
# ===========================================================================

def test_the_constructors_paste_mode_write_is_dead_on_the_first_open(app):
    """`:46` against `Roi.java:72` and `Roi.java:2163` -- **three lines in two files.**

    `pasteMode` starts at `Blitter.COPY` and `:46` sets it to `Blitter.COPY`, so
    `setPasteMode`'s `if (transferMode==pasteMode) return;` takes the early arm and the
    constructor's only statement about the model does nothing at all: no assignment and no
    `updateAndDraw`. The redraw is the observable, and it is counted through the front image's
    repaint seam -- `imp.repaint_listener`, which `ImagePlus.draw` is the `win!=null` test of.

    **The reference cannot see this.** `command-effects.tsv:96` moves no pixel key, so a port
    that skipped `:46` entirely would produce the same green cell; the assertion is against
    the source and the docstring says so.
    """
    seen = []
    imp = ImagePlus("s", __import__("numpy").zeros((4, 4), dtype="uint8"))
    imp.repaint_listener = seen.append
    WindowManager.set_current_image(imp)

    assert roi_module.get_current_paste_mode() == blitter.COPY     # Roi.java:72
    paste_controller.reset_paste_mode()                            # :46
    assert roi_module.get_current_paste_mode() == blitter.COPY
    assert seen == [], "Roi.java:2163 returned before the redraw"


def test_the_same_write_is_live_once_a_mode_has_been_chosen(app):
    """The other half of the same statement, which is what makes it worth transcribing.

    Pick *Blend*, run `:46`, and now the argument differs from the field: the assignment
    happens and `Roi.java:2165-2167` repaints the front image. So the constructor's one model
    statement is dead in a fresh session and live on every open after a user has touched the
    `Choice` -- and the guard that decides between the two is fourteen lines and one class
    away.
    """
    seen = []
    imp = ImagePlus("s", __import__("numpy").zeros((4, 4), dtype="uint8"))
    imp.repaint_listener = seen.append
    WindowManager.set_current_image(imp)

    paste_controller.item_state_changed(1)                         # *Blend*
    assert roi_module.get_current_paste_mode() == blitter.AVERAGE
    assert len(seen) == 1

    paste_controller.reset_paste_mode()                            # :46, now a real write
    assert roi_module.get_current_paste_mode() == blitter.COPY
    assert len(seen) == 2


def test_a_second_click_does_not_reset_the_mode_and_a_reopen_does(app, clicking):
    """`:18-21` returns **above** `:46`, which is the behaviour those two guards compose into.

    A user on *Blend* who clicks the row again keeps *Blend*, because the constructor returns
    at `:20`; the same user who closes the window and clicks again is put back on *Copy*,
    because `:82` cleared `instance` and the constructor ran whole. One statement, two
    behaviours, and neither is visible in any committed cell.
    """
    executer.run(PASTE_CONTROL)
    win = paste_controller.instance
    win.mode.setCurrentIndex(1)                                    # *Blend*
    assert roi_module.get_current_paste_mode() == blitter.AVERAGE

    executer.run(PASTE_CONTROL)                                    # the second click
    assert paste_controller.instance is win
    assert roi_module.get_current_paste_mode() == blitter.AVERAGE  # :46 was not reached

    win.close()
    executer.run(PASTE_CONTROL)                                    # and the reopen
    assert roi_module.get_current_paste_mode() == blitter.COPY     # :46 was


def test_the_window_never_reads_the_mode_it_is_about(app, clicking):
    """`:43` seeds the `Choice` from a **string literal** and not from `Roi.getPasteMode()`.

    So a window opened over a session already on *Blend* shows *Copy*, and `:46` three
    statements later makes the display true. That is ij1 keeping the widget and the static in
    step by overwriting the static, which is the opposite of what `LineWidthAdjuster.java:56`
    does one row over -- `new TextField(""+Line.getWidth(), 4)` seeds its field *from* the
    model. Two `PlugInFrame` rows, two directions, and this one loses the user's setting.
    """
    roi_module.paste_mode = blitter.AVERAGE
    executer.run(PASTE_CONTROL)
    assert paste_controller.instance.mode.currentText() == "Copy"
    assert roi_module.get_current_paste_mode() == blitter.COPY


# ===========================================================================
# 5. `ij.gui.Roi`'s static, and the reader it does not have
# ===========================================================================

def test_the_static_starts_where_blitter_says_and_is_written_only_here(app):
    """`Roi.java:72`, `protected static int pasteMode = Blitter.COPY`.

    `0` is asserted through `blitter.COPY` rather than as a literal because the numbers are
    `switch` labels in four blitters, not an enumeration of convenience.
    """
    assert roi_module.paste_mode == blitter.COPY == 0
    assert roi_module.get_current_paste_mode() == roi_module.paste_mode


def test_setting_the_mode_it_already_holds_repaints_nothing(app):
    """`Roi.setPasteMode`'s first statement, `Roi.java:2163`, on its own.

    Asserted apart from `:46` because it is a property of `Roi` and every future caller gets
    it: `ij.macro.Functions:2979` restores a saved mode through the same door, and a macro
    that saved and restored the same value must not repaint.
    """
    seen = []
    imp = ImagePlus("s", __import__("numpy").zeros((4, 4), dtype="uint8"))
    imp.repaint_listener = seen.append
    WindowManager.set_current_image(imp)

    roi_module.set_paste_mode(blitter.COPY)                        # equal -- :2163
    assert seen == []
    roi_module.set_paste_mode(blitter.XOR)                         # different -- :2164-2167
    assert len(seen) == 1
    assert roi_module.get_current_paste_mode() == blitter.XOR


def test_the_write_lands_with_no_image_in_front(app):
    """`:2166`'s `if (imp!=null)` -- the field moves whether or not anything is showing.

    The row is clickable with no image open, which is what makes this arm reachable from a
    menu rather than only from a macro, and a transcription that guarded the assignment on the
    image would lose the setting silently.
    """
    WindowManager.reset()
    assert WindowManager.current_image is None
    roi_module.set_paste_mode(blitter.OR)
    assert roi_module.get_current_paste_mode() == blitter.OR


def test_the_static_gained_exactly_one_reader_and_it_is_the_row_the_ruling_named(app):
    """**It was write-only, and `options.py`'s ruling was why that was finished work.**

    ij1's two readers are `Roi.endPaste` (`Roi.java:1762`) and `ImagePlus.paste`
    (`ImagePlus.java:2972`), both on the clipboard path, and `Edit > Paste` did not run in
    this port. The ruling quoted in `ij1/roi.py` is *writing the value ij1 writes is the row's
    job, and having a reader for it is the other row's job*.

    **[#527](https://github.com/aseeber/PyFiji/issues/527) is the other row, and this test is
    the ruling being cashed rather than falsified.** `ij1/image_plus.py` now names the field's
    module and calls `get_current_paste_mode` at `ImagePlus.java:2972`'s own line, so the
    empty set that used to be the load-bearing assertion here has one member and the test
    says which. The second ij1 reader, `Roi.endPaste`, is still inert — the macro arm blits
    through `copyBits` and parks no clipboard on a selection — so *one* of the two, exactly.

    Derived rather than asserted from the docstring, and in three parts because the field, its
    reader and its writer go stale differently. `_sites_naming` counts **references** and not
    definitions, so a `def` is not its own site:

      * the field is referenced in two modules — its own, and the one row that blits with it;
      * the reader is referenced from `image_plus`, which is that row's door, **and from
        `ij1/functions.py`**;
      * the writer is referenced from this row's module and **from `ij1/functions.py`**.

    **The pair arrived together and in one statement**, which is the point of asserting both:
    [#596](https://github.com/aseeber/PyFiji/issues/596)'s `Functions._settings_pairs` is
    `saveSettings`/`restoreSettings`, `Functions.java:2939` and `:2979`, and a *round trip*
    names the getter and the setter in the same tuple or neither. So the reader's set and the
    writer's set grew by the same module on the same landing, and a landing that moved only
    one of them would be a half-built pair — which is the shape `SETTINGS_ABSENT` declares
    rather than ships. The ruling quoted above is unchanged by it: the macro language reads
    this field to put it *back*, which is neither of ij1's two readers and is not a row.

    A further module naming any of the three is a real change and fails here.
    """
    assert _sites_naming("paste_mode") == {
        "pyfiji/ij1/roi.py",
        "pyfiji/ij1/image_plus.py",
        "pyfiji/ij1/macro_builtins_roi_color.py",
    }
    assert _sites_naming("get_current_paste_mode") == {"pyfiji/ij1/image_plus.py",
                                                       "pyfiji/ij1/functions.py"}
    assert _sites_naming("set_paste_mode") == {
        "pyfiji/ij1/paste_controller.py",
        "pyfiji/ij1/functions.py",
        "pyfiji/ij1/macro_builtins_image_io.py",
    }


def _sites_naming(name):
    """Every tracked file under `src/pyfiji` that **references** `name`, as posix paths.

    A reference is an `ast.Name` load or store or an `ast.Attribute` access, so a `def` is not
    its own site and neither is a `global` statement. That is the distinction the assertions
    above need: *defined here and called nowhere* is a different fact from *not present*.

    `git ls-files` rather than a walk, for the reason `tools/prose_pins.py` and
    `tools/redaction_sweep.py` both give: an untracked scratch file is not part of the tree
    the claim is about, and a derivation that read one would answer differently before and
    after a commit.
    """
    listed = subprocess.run(["git", "ls-files", "src/pyfiji"], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.split()
    hits = set()
    for rel in listed:
        if not rel.endswith(".py"):
            continue
        path = ROOT / rel
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Name) and node.id == name:
                hits.add(rel[len("src/"):])
            elif isinstance(node, ast.Attribute) and node.attr == name:
                hits.add(rel[len("src/"):])
    return hits


# ===========================================================================
# 6. What `PlugInFrame` actually backs, and the three rows the refusal census cannot see
# ===========================================================================

#: Every row of the team's menu whose backing class is an ij1 class extending
#: `ij.plugin.frame.PlugInFrame`, derived below and pinned here so a new one is a finding.
#: Nine, and `tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` puts the same class at **six**.
#: Both are right and section 6 is about the difference.
IJ1_PLUG_IN_FRAME_ROWS = (
    "Color Threshold...",
    "Commands...",
    "Curve Fitting...",
    "Line Width... ",
    "Monitor Memory...",
    PASTE_CONTROL,
    "ROI Manager...",
    "Record...",
    "Synchronize Windows",
)


def test_the_class_backs_nine_rows_and_the_refusal_census_sees_six(app):
    """**The census taken off refusal sentences undercounts the class's customers by three,
    and each of the three is invisible for a different reason.**

    `tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` reads the queue's largest entry by asking
    each *refusal sentence* which window class it names, and puts `PlugInFrame` at six. That is
    the right answer to *how many labels are waiting on this class* and the wrong one to *how
    many rows the class backs*, because a sentence only exists where a module wrote one:

        Line Width...        runs -- the mechanism's own ticket (#406) built it
        Color Threshold...   runs, and names the class on an arm the reference never takes
        Paste Control...     had no module at all until #330

    So the class's true customer count is nine, and #406's *"the entry will fall in groups of
    8, 6, 3, 2, 2, 2 and 1"* is a prediction about the **queue** rather than about the class.
    The two numbers coming apart is not a defect in either instrument -- it is what it costs to
    measure a class by the prose of the rows that stopped at it, and the correction is to
    derive the population from the inventory, which is what this does.
    """
    by_label = {}
    for row in cs.leaves():
        if row["super"] == PLUG_IN_FRAME and row["klass"].startswith("ij.plugin.frame."):
            by_label.setdefault(row["label"], row)
    assert tuple(sorted(by_label)) == tuple(sorted(IJ1_PLUG_IN_FRAME_ROWS))

    live = cs.live_refusals()
    refusing = {label for label in by_label
                if label in live and cs.mechanism_named(live[label]) == MECHANISM}
    assert len(by_label) == 9
    # **6 -> 5 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, which builds
    # `ij.plugin.frame.RoiManager` and frees `ROI Manager...`. The census and the class part
    # company **from the other side** for the first time: every earlier gap between nine and
    # six was a row whose module never wrote a sentence, and this one is a row whose sentence
    # was *paid*. So the four below are now three different kinds of non-refuser — one the
    # mechanism's own ticket built, one that names the class on an arm the reference never
    # takes, one that had no module, and one whose subclass body landed — and the derivation
    # cannot tell them apart, which is exactly why it is a derivation and not a list.
    #
    # #406's *"the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1"* gets its first group
    # of **one** here, and it is the largest class in the prediction's population.
    #
    # **5 -> 4 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, which builds this
    # class's subclass body for `Commands...`. #406's *"the entry will fall in groups of 8, 6,
    # 3, 2, 2, 2 and 1"* gets its **second** group of one, back to back with #537's, and the
    # two together are what the prediction got wrong: it assumed each window *class* would be
    # paid at once, and `PlugInFrame`'s nine labels are coming off one subclass body at a time.
    # A prediction about groups is a prediction about what a ticket is shaped like, and these
    # tickets are shaped like bodies rather than like classes.
    #
    # **4 -> 3 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, a **third**
    # consecutive group of one and a third consecutive subclass body — `Synchronize Windows`.
    # What three in a row settles is the half of #406's prediction that was still open after
    # #535's entry above: it is not that the groups are small, it is that a group is whatever
    # one ticket can carry, and a `PlugInFrame` label is one body. The three bodies were 2,987
    # lines, 192 and 1,208, and each cost exactly one label — so the size of the group tells
    # you nothing about the size of the ticket, which is the inverse of the reading #301
    # started and the clearest instance of it in this file.
    #
    # **3 -> 2 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, a **fourth**
    # consecutive group of one and a fourth consecutive subclass body — `Curve Fitting...`,
    # 328 lines. Four bodies at 2,987, 192, 1,208 and 328 lines, one label each, and the
    # entry above's reading is now as well evidenced as it can be from this class: the
    # group size is what one ticket can carry and the body size predicts nothing. What is
    # left refusing is `Monitor Memory...` and `Record...`, and the two remaining bodies are
    # 192 and 1,029 lines — so the next group of one could come from either end again.
    #
    # **2 -> 1 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, a **fifth**
    # consecutive group of one, and it came from the *large* end: `Recorder.java` is 1,029
    # lines, the largest body this entry has had, against #588's 328 one landing earlier.
    # Five bodies at 2,987, 192, 1,208, 328 and 1,029 lines, one label each. The entry
    # above's reading is now as well evidenced as this class can make it — **the group size
    # is what one ticket can carry and the body size predicts nothing** — and the sentence
    # directly above it got to make a two-way prediction and was right: the next group of one
    # did come from the other end.
    #
    # **1 -> 0 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, a **sixth**
    # consecutive group of one, and **the entry is empty**: `Monitor Memory...` was the last
    # of the nine. Six bodies at 2,987, 192, 1,208, 328, 1,029 and **134** lines, one label
    # each — and the sixth is the smallest by a factor of two and a half, which the reading
    # above predicts nothing about and is not supposed to.
    #
    # **What the last one settles is the other half of #406's prediction.** The groups came
    # off as 8, 1, 1, 1, 1, 1 and 1 against a predicted 8, 6, 3, 2, 2, 2 and 1 — right about
    # the first and the total, wrong about every group in between, and wrong in one
    # direction throughout. A prediction about group sizes is a prediction about what a
    # ticket is shaped like, and six of the seven tickets were shaped like one body. The
    # last of them was not shaped like a body at all: `MemoryMonitor`'s 134 lines were
    # transcribable from the day the class was filed, and what held the row was a rounding
    # case in a rasteriser, a loop that needed ADR 0009 ruled over it, and a file ADR 0011
    # forbade. So the final group of one is the one instance where the body was never the
    # thing being paid — which is also why it is the smallest.
    assert len(refusing) == 0
    assert sorted(set(by_label) - refusing) == ["Color Threshold...", "Commands...",
                                                "Curve Fitting...", "Line Width... ",
                                                "Monitor Memory...", PASTE_CONTROL,
                                                "ROI Manager...", "Record...",
                                                "Synchronize Windows"]


def test_no_row_this_class_backs_is_left_unanswered(app):
    """#330 empties the `PlugInFrame` group of *undischarged* rows, which #406 could not.

    Every one of the nine now either runs or refuses with a mechanism the survey recognises,
    so the group's remaining six are a queue behind a named absence rather than a backlog --
    ADR 0014's #106 addendum read over a class instead of a bucket. `Paste Control...` was the
    last of the nine in `backlog_rows` with bucket `NotBuilt`, and it is the bucket the
    destination oracle is about.
    """
    ours, commands = cs.pyfiji_rows()
    backlog = {}
    for row in cs.backlog_rows(ours, commands):
        backlog.setdefault(row["label"], set()).add(row["bucket"])
    unanswered = {label: buckets for label, buckets in backlog.items()
                  if label in IJ1_PLUG_IN_FRAME_ROWS and buckets != {"NeedsMechanism"}}
    assert unanswered == {}, unanswered
    assert PASTE_CONTROL not in backlog


def test_the_two_rows_that_run_on_the_frame_are_its_two_extremes(app):
    """The mechanism is a window, not *a window plus a thread*, and two rows now say so.

    `ui/line_width_adjuster.py` carries a `Runnable` worker because a slider dragged across
    300 values would run 300 `updateWideLine`s on the event thread; `PasteController`
    implements `ItemListener` and nothing else (`:10`), so there is nothing to move off it.
    Asserted by the absence of the thread rather than by prose, because *"the frame does not
    require a worker"* is exactly the claim a second row exists to support.
    """
    from pyfiji.ui.line_width_adjuster import LineWidthAdjusterWindow

    assert hasattr(LineWidthAdjusterWindow, "_worker")
    assert not hasattr(PasteControllerWindow, "_worker")
    win = PasteControllerWindow()
    assert not hasattr(win, "worker_idle")
    win.close()


# ===========================================================================
# 7. `IJ.register`, and the sentence that said one row made the call
# ===========================================================================

def test_ij_register_is_reached_by_three_rows_and_this_is_the_second(app, clicking):
    """`PasteController.java:24`, and the correction it forced in `ij1/ij.py`.

    `IJ.register`'s docstring read *"`Add Specified Noise...` is the only row in the menu that
    makes the call"*. It was two rows as of #330, and they are unlike: `Filters.java:84`'s is
    inside a per-slice loop protecting `Filters.sd`, and this one is a constructor statement
    protecting a `Frame` whose only static is its own `instance`.

    **The third arrived with [#547](https://github.com/aseeber/PyFiji/issues/547)** —
    `SyncWindows.java:104`, in the same constructor position as this one — and it arrived
    without stranding a sentence, which is what the derivation below was put here for. The
    two frames are the reading: both make the call from between `WindowManager.addWindow` and
    the layout, and `ij.plugin.frame.SyncWindows` holds **two** statics where
    `PasteController` holds one, so the third site is also the first where what the call
    protects is more than a singleton.

    The call sites are derived out of `git ls-files` rather than listed, so the next row to
    make the call moves this set instead of stranding another sentence. `ij.IJ.registered`
    is a log and not ij1's set -- `ImageJ.java:695`'s `if (!classes.contains(c))` makes a
    repeat a no-op there and an entry here, which `ij1/ij.py` declares.
    """
    assert _sites_naming("register") >= {"pyfiji/ij1/filters.py",
                                         "pyfiji/ui/paste_controller.py",
                                         "pyfiji/ui/sync_windows.py"}

    before = len(IJ.registered)
    executer.run(PASTE_CONTROL)
    assert IJ.registered[before:] == [paste_controller.PasteController]   # :24

    # And the second click returns at `:20`, above `:24`, so it registers nothing.
    executer.run(PASTE_CONTROL)
    assert IJ.registered[before:] == [paste_controller.PasteController]
