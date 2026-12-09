"""[#302](https://github.com/aseeber/PyFiji/issues/302) — `ij.gui.RoiDefaultsDialog`'s two rows.

`src/pyfiji/ij1/roi_defaults_dialog.py` is the reading. This file is the oracle under each
of its claims, and there are four kinds:

1. **The refusal, under three measurers, with its margins.** The row stops in
   `generic_dialog.arrange_grid` and the finding is that it does so by **one pixel** on the
   font PyFiji actually draws. So these tests pin `needs` and `has` rather than the raise:
   a verdict that survives by a pixel is one a font table can flip, and a test that asserted
   only *"it refuses"* would go on passing while the reason evaporated.
2. **What the reference and `docs/wayfinder/empty-cells.tsv` already settled** — the
   identity arm. The row's measured cell is empty because ij1's listener wrote back what it
   read, and PyFiji's macro arm gets as far as the same first write.
3. **One divergence, measured rather than argued.** `roi.set_color` reaches every selection
   and neither of the two toolbar icons `RoiDefaultsDialog.java:50-51` repaints.
4. **The `Roi` statics themselves**, including the group-names round trip the empty-cells
   ruling asks somebody to re-drive. PyFiji can walk it from here even though the row cannot.

**No Fiji launch and no capture**: every assertion is either source, a committed cell, or
`generic_dialog`'s own measurer seam, which exists so a dialog's geometry is assertable with
no toolkit installed.
"""
from __future__ import annotations

import inspect
import pathlib
import re
import sys
import types

import pytest

from pyfiji.ij1 import fonts, generic_dialog, macro, prefs, roi as roi_module, toolbar
from pyfiji.ij1 import roi_defaults_dialog as rdd
from pyfiji.ij1.executer import COMMANDS, MECHANISM_GAPS, NeedsMechanism, is_built
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                      # noqa: E402

JAVA = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
        / "ImageJ-1.54p" / "ij" / "gui" / "RoiDefaultsDialog.java").read_text()

#: The two paths #302 owns, off the issue body's own marker, written out rather than
#: re-derived so that a row silently leaving a menu fails here too.
OWNED_PATHS = ("<roipopup> > Roi Defaults...", "Edit > Options > Roi Defaults...")

#: The label both of them send. `ImageCanvas.addRoiPopupMenu` passes `null` for the popup
#: row's action command, so AWT falls back to the item's text — `roi-popup.md` §1.
LABEL = "Roi Defaults..."


def real(text):
    """ij1's own measured advances at `Dialog 12`, the font a `GenericDialog` has —
    `test_profiler.real`, for its reason."""
    return fonts.java_string_bounds_width(text, 12)


def crude(text):
    """7 px per character. `test_fft.crude`."""
    return 7 * len(text)


def zero(_text):
    """0 px for every string; what is left is the insets."""
    return 0


#: `(name, measurer, needs, has)` for the message cell at `:30`, measured. The margins are
#: 1, 19 and 22 px — #324's row had 90 and #325's 34, so this is the narrowest of the three
#: by an order of magnitude and the reason these numbers are pinned individually.
MARGINS = (("real", real, 214.0, 213.0),
           ("crude", crude, 253, 234),
           ("zero", zero, 64, 42))


@pytest.fixture(autouse=True)
def _clean():
    """The five `roi` statics this row writes, plus the two process-wide globals a dialog
    touches.

    `roi.ROI_COLOR` is the one that would leak furthest: `Roi.color`, `draw_roi` and
    `overlay_commands` all read it at call time, so a test that left it red would recolour
    every selection every later test draws. `prefs.reset()` for the session `set` that
    `save_group_names` makes.
    """
    saved = (roi_module.ROI_COLOR, roi_module.default_group, roi_module.group_color,
             roi_module.default_stroke_width, roi_module.group_names_string,
             roi_module.group_names, roi_module.group_names_changed)
    yield
    (roi_module.ROI_COLOR, roi_module.default_group, roi_module.group_color,
     roi_module.default_stroke_width, roi_module.group_names_string,
     roi_module.group_names, roi_module.group_names_changed) = saved
    macro.set_options(None)
    generic_dialog.measurer = None
    IJ.logs.clear()
    IJ.beeps = 0
    prefs.reset()


# ===========================================================================
# 1. The refusal, and the pixel it survives by
# ===========================================================================
def _message_cell(gd):
    """The `addMessage` cell — the one that spans both columns and overflows."""
    return next(c for c in gd.cells
                if c.kind == "Label" and c.text == "Color predefined if group>0")


@pytest.mark.parametrize("name,measure,needs,has", MARGINS)
def test_the_dialog_refuses_on_the_column_growth_pass_under_every_measurer(
        name, measure, needs, has):
    """`roi_defaults_dialog` builds it and `layout` will not lay it out, under ij1's own
    advances, a crude 7-px-per-character stand-in, and a measurer that says every string is
    zero pixels wide.

    The **numbers** are the assertion. `arrange_grid`'s message carries `needs` and `has`,
    so a font table that moved `Color predefined if group>0` down by two pixels — or a
    `Name:` field widened from 15 columns to 16, which is +7 on `col_w[1]` — would make this
    dialog fit under `real` while still failing the other two, and only a test that reads
    the pair can tell.
    """
    gd, _snapshot = rdd.roi_defaults_dialog()
    gd._add_buttons()
    with pytest.raises(NotTranscribed) as exc:
        gd.layout(measure)
    assert "column-growth pass" in str(exc.value)
    assert f"needs {needs}px where they give {has}px" in str(exc.value)


def test_the_margin_on_ij1s_own_advances_is_one_pixel():
    """The finding, stated as its own test because it is the claim a reader will doubt.

    214 px against 213 — where #324's `FFT Options...` needed 90 against 0 and #325's
    `Plots...` 166 against 132. Two of the three inputs are named here so that a change to
    either fails with the arithmetic in front of the reader: the message's own advance
    (150 px, plus a `Label`'s 14 px of peer padding and `setInsets(2, 50, 5)`'s 50 px left
    inset) and `col_w`, which is `Stroke width:`'s 84 px label beside the 15-column
    `Name:` field's 129.
    """
    assert real("Color predefined if group>0") == 150.0
    assert real("Stroke width:") + 14 == 84.0
    needs, has = 214.0, 213.0
    assert 150.0 + 14 + 50 == needs
    assert 84.0 + 129 == has
    assert needs - has == 1.0


@pytest.mark.parametrize("name,measure,needs,has", MARGINS)
def test_the_message_is_the_first_overflow_and_under_zero_it_is_not_the_only_one(
        name, measure, needs, has):
    """Which spanning cells are over the line, and the third shape of this refusal.

    `arrange_grid` raises on the first cell it reaches in insertion order, so the message at
    `:30` is what the raise names under all three measurers — and the count behind it is
    **one**, which no other dialog that reaches this refusal can say. Under the zero measurer
    the OK/Cancel panel `_add_buttons` builds needs 43 px against the same 42 and joins it,
    so a fix that widened the message alone would move this refusal rather than remove it.

    Asserted by **emptying the message and laying the dialog out again**, which is the
    experiment a fixer would run: under ij1's advances and the crude measurer that is enough
    and the dialog packs, so the message really was the only cell over the line. Under the
    zero measurer it is not enough twice over — `setInsets(2, 50, 5)`'s left inset alone
    still beats two columns 42 px wide, and the button panel is over them as well.
    """
    gd, _snapshot = rdd.roi_defaults_dialog()
    panel = gd._add_buttons()
    message = _message_cell(gd)
    assert gd.cells.index(message) < gd.cells.index(panel)
    assert message.preferred_size(measure)[0] + 50 == needs
    panel_needs = panel.preferred_size(measure)[0]
    assert (panel_needs > has) == (name == "zero"), (name, panel_needs, has)
    if name == "zero":
        assert (panel_needs, has) == (43, 42)

    message.text = ""
    if name == "zero":
        with pytest.raises(NotTranscribed):
            gd.layout(measure)
    else:
        assert gd.layout(measure)[0] == has


# ===========================================================================
# 2. The two doors, and the two rows
# ===========================================================================
def test_the_two_doors_name_two_mechanisms_and_that_is_the_reading():
    """~~`MENU_GAPS` answers the click and `arrange_grid` answers a Python caller, and the
    two have to agree.~~

    **They do not agree and they must not**, which is
    [#502](https://github.com/aseeber/PyFiji/issues/502)'s correction to this test. This row
    has two walls, one per arm, and `MENU_GAPS` holds one sentence:

      * a **click** cannot draw the dialog at all — `arrange_grid`'s fourth dialog, over by
        one pixel on ij1's own advances, asserted everywhere else in this file;
      * the **macro arm** `command-effects.tsv:140` records never lays out at all
        (`GenericDialog.showDialog` returns at `:1509-1512`) and reaches
        `dialogItemChanged`, whose third statement is `Toolbar.repaintTool`.

    `report_mechanism_queue`'s published meaning decides which one the table carries: *one
    label here is one label that runs the day that mechanism lands*. Landing the growth pass
    would leave this row exactly where it is; landing the toolbar repaint would let its
    measured arm finish.

    **[#539](https://github.com/aseeber/PyFiji/issues/539) landed the toolbar repaint and
    the sentence paid out exactly**: one label named it and that one label runs. What this
    test now holds is the *other* half of #502's ruling — the click arm's raise is
    unchanged, and it is still not a verdict. So the row is in `MENU_ROWS`, `MECHANISM_GAPS`
    has nothing for it, and `arrange_grid` still refuses to draw its dialog.
    """
    assert LABEL not in MECHANISM_GAPS
    factory, argument = COMMANDS[LABEL]
    assert factory is rdd.RoiDefaultsDialog and factory is not NeedsMechanism
    assert argument == rdd.MENU_ROWS[LABEL] == ""
    assert is_built(factory, LABEL)
    assert "Toolbar.repaintTool" not in {n for n, _ in cs.MECHANISM_NAMES}, (
        "retired from the vocabulary on the commit that built it")
    generic_dialog.measurer = lambda: real
    with pytest.raises(NotTranscribed) as exc:
        rdd.RoiDefaultsDialog().run("")
    assert "column-growth pass" in str(exc.value), "the click arm, unchanged"


def test_the_swallow_is_still_there_and_this_row_no_longer_needs_it():
    """~~**The sharp half of #502's ruling for this row**, and the reason it is the one of
    the seven labels that ticket re-read that stays in `MECHANISM_GAPS`.~~

    `GenericDialog.notifyListeners` catches a listener's exception, beeps and logs it
    (`GenericDialog.java:1859-1863`) — transcribed, because a modal dialog over the input is
    worse than a logged error. **That was the argument for keeping a registry refusal here**:
    without one, the row would report success having written `Roi.defaultColor` and none of
    the three settings below the repaint, and a row that under-performs silently is worse
    than one that refuses (ADR 0018 §2).

    The argument stops applying when the listener stops raising, which is what #539 did, and
    this test is kept rather than deleted because **the swallow is still live for every other
    `DialogListener` in the tree**. So it asserts both halves at once: this row's listener
    returns `True` through `notify_listeners` and logs nothing, and a listener that *does*
    raise is still swallowed into one `ERROR: ` line rather than propagating.
    """
    gd, _snapshot = rdd.roi_defaults_dialog()
    assert rdd.RoiDefaultsDialog().dialog_item_changed(gd, None) is True
    IJ.logs.clear()

    gd2, _ = rdd.roi_defaults_dialog()
    gd2.add_dialog_listener(rdd.RoiDefaultsDialog())
    gd2.notify_listeners(None)
    assert IJ.logs == [] and IJ.beeps == 0, "nothing to swallow any more"

    class _Raiser:
        def dialog_item_changed(self, gd, event):
            raise NotTranscribed("PyFiji has no something yet")

    gd3, _ = rdd.roi_defaults_dialog()
    gd3.add_dialog_listener(_Raiser())
    gd3.notify_listeners(None)
    assert len(IJ.logs) == 1 and IJ.logs[0].startswith("ERROR: "), (
        "GenericDialog.java:1859-1863 is unchanged; only this row stopped needing it")


def test_both_owned_rows_are_still_shown_and_now_run():
    """#302's destination criterion as a test rather than only as a tool run: one label at
    two paths, and both of them answer.

    ~~both of them `NeedsMechanism`~~ — both of them **run** as of #539. The label leaves
    `backlog_rows` entirely, which is the shape of this assertion's change: a row that runs
    is not in a bucket, it is out of the backlog.
    """
    ours, commands = cs.pyfiji_rows()
    backlog = {r["path"]: r["bucket"] for r in cs.backlog_rows(ours, commands)}
    shown = {r["path"] for r in ours}
    for path in OWNED_PATHS:
        assert path in shown, path
        assert path not in backlog, path
    for row in ours:
        if row["path"] in OWNED_PATHS:
            assert cs.classify_row(row, commands) == "runs", row["path"]


def test_the_mechanism_queue_is_keyed_by_label_so_two_of_its_entries_are_two_rows():
    """**The queue's unit is a label and its sentence says rows**, and this ticket is what
    made that visible rather than what caused it.

    `command_survey.live_refusals` returns `label -> sentence`, so
    `--pane mechanism`'s *"N rows are transcribed and still refuse"* counts labels; the
    partition's `NeedsMechanism` bucket counts rows. The two disagree by exactly the number
    of refusing labels that sit at more than one path, and there were two:

        ~~Measure~~        Analyze > Measure          <roipopup> > Measure
        Roi Defaults...    Edit > Options > ...       <roipopup> > Roi Defaults...

    `Measure` was already one of them before #302 — so the pane's promise, *"one row here is
    one row that runs the day that mechanism lands"*, was undercounting by one and then by
    two. **[#508](https://github.com/aseeber/PyFiji/issues/508) built `Measure` and took
    both of its rows out at once**, which is the first time this set has shrunk and is the
    one direction the paragraph above never considered: it was written against a set that
    could only grow. The undercount went back to one and `Roi Defaults...` was the whole of
    it.

    **[#539](https://github.com/aseeber/PyFiji/issues/539) built this row and the set is now
    empty**, so the pane's promise is exact for the first time since it was written: every
    label in the mechanism queue sits at exactly one path, and *"N rows are transcribed and
    still refuse"* counts rows as well as labels. That is a property of today's queue and not
    of the derivation — the next refusing label that lands on two paths makes it false again
    — which is why the assertion is still the **set** and not a number.
    """
    ours, commands = cs.pyfiji_rows()
    live = cs.live_refusals()
    paths = {}
    for row in ours:
        if cs.classify_row(row, commands) == "NeedsMechanism":
            paths.setdefault(row["command"], []).append(row["path"])
    assert set(paths) == set(live)
    multi = {label for label, seen in paths.items() if len(seen) > 1}
    assert multi == set()
    assert sum(len(seen) for seen in paths.values()) == len(live) + len(multi)


# ===========================================================================
# 3. The macro arm: the identity write, then the toolbar
# ===========================================================================
def test_the_macro_arm_reaches_the_listener_and_now_runs_it_to_the_end():
    """#144's fork, both arms answered and by different names.

    Under macro options `GenericDialog.show_dialog` disposes without laying anything out
    (`:1509-1512`), and `dispose -> finalize_recording` calls `dialogItemChanged(gd, None)`
    once — which is `docs/wayfinder/empty-cells.tsv`'s reading of why the reference's cell is
    empty. ~~So this arm gets past the geometry and stops four statements later, at the two
    `Toolbar.repaintTool` calls PyFiji cannot honour.~~ It gets past the geometry and runs
    the listener whole.

    **The two repaints are the observable** and they go through `toolbar.repaint_listener`,
    which is `Toolbar.getInstance()`'s far end — so this test installs one and reads the two
    rectangles. `Toolbar.POINT` is tool id 7 at strip index 6 and `WAND` is id 8 at index 7,
    which is `toolIndex`'s switch (`Toolbar.java:1093-1094`) and the whole reason the two
    numbers are not each other.

    No beep and no log: the swallow at `GenericDialog.java:1581-1586` has nothing to catch.
    """
    painted = []
    toolbar.repaint_listener = lambda *rect: painted.append(rect)
    try:
        macro.set_options("color=yellow width=0 group=0 name=[0 = no group]")
        rdd.RoiDefaultsDialog().show_dialog()
    finally:
        toolbar.repaint_listener = None
    assert IJ.beeps == 0
    assert IJ.logs == []
    assert painted == [(toolbar.button_x(6), 1, toolbar.BUTTON_WIDTH,
                        toolbar.BUTTON_HEIGHT - 1),
                       (toolbar.button_x(7), 1, toolbar.BUTTON_WIDTH,
                        toolbar.BUTTON_HEIGHT - 1)]
    assert toolbar.tool_index(toolbar.POINT) == 6
    assert toolbar.tool_index(toolbar.WAND) == 7


def test_the_macro_arm_writes_the_colour_it_read_which_is_why_the_cell_is_empty():
    """The identity arm, in PyFiji's terms. `:48`'s `Roi.setColor` is **above** the raise, so
    the listener does move a static before it stops — and what it writes is the colour the
    dialog was opened with, because `:46`'s `getNextChoice` gives back the name `:18` put in
    the field.

    That is the whole of `empty-cells.tsv`'s ruling for this row (*"identity arm — wrote back
    what was there"*) and the reason `Roi.setColor` reaching no watched preference key does
    not matter to the measured cell: nothing moved to be watched.

    The second half is the arm that is **not** the identity: driven with `color=red`, the same
    listener leaves `ROI_COLOR` red before it stops. So the write is real and the reference
    measured the one value that hides it.

    **Only a macro string that names the key can move it**, which is `macro-fork.tsv`'s
    reason for calling this row `no fork site`: `getNextChoice` is one of the five readers
    that take `Macro.getValue(options, label, <the widget's own text>)`, so an options string
    without `color=` hands back what a click on OK would. This dialog has no checkbox, and
    `getNextBoolean` is the one reader that discards the widget's default — so the two arms
    of #144's fork read the same values here by construction.
    """
    assert roi_module.get_color() == (255, 255, 0)
    macro.set_options("color=yellow width=0 group=0 name=[0 = no group]")
    rdd.RoiDefaultsDialog().show_dialog()
    assert roi_module.get_color() == (255, 255, 0)

    IJ.logs.clear()
    macro.set_options("color=red width=0 group=0 name=[0 = no group]")
    rdd.RoiDefaultsDialog().show_dialog()
    assert roi_module.get_color() == (255, 0, 0)

    # And an options string that does not name the key at all, from a colour that is neither
    # the field's first item nor its default: `getNextChoice` hands back the widget's own
    # text, so the listener writes magenta over magenta. A reader that fell to the Choice's
    # first item would write red here, which is what makes this the discriminating arm.
    IJ.logs.clear()
    roi_module.set_color((255, 0, 255))
    macro.set_options("width=0 group=0 name=[0 = no group]")
    rdd.RoiDefaultsDialog().show_dialog()
    assert roi_module.get_color() == (255, 0, 255)


# ===========================================================================
# 4. The divergence: a colour that reaches every selection and no toolbar icon
# ===========================================================================
class _ColourRecorder:
    """Every `set_color` one icon's op walk makes, in order, and nothing else.

    `toolbar._icon` is the only place a `("C", ...)` sentinel is resolved, so the pen is
    where the question has to be asked: a table holding `("C", "ROI")` says nothing about
    what gets painted until something walks it. Every other primitive is a no-op here —
    this records colours, not pixels, and `tests/test_toolbar_vs_fiji.py` is where the
    pixels are graded against Fiji's own strip.
    """

    def __init__(self):
        self.colours = []

    def set_color(self, c):
        self.colours.append(c)

    def __getattr__(self, _name):
        return lambda *args, **kwargs: None


def _colours_drawn(ops):
    rec = _ColourRecorder()
    toolbar._icon(rec, ops, 0, 0, (255, 255, 255), (0, 0, 0))
    return rec.colours


def test_set_color_reaches_every_selection_and_both_toolbar_icons():
    """~~`RoiDefaultsDialog.java:50-51` repaints `Toolbar.POINT` and `Toolbar.WAND` because
    both icons are drawn in `Roi.getColor()`. PyFiji cannot honour those two lines, and the
    reason is not the repaint — it is that `ij1/toolbar.py` does
    `from pyfiji.ij1.roi import ROI_COLOR` and resolves the *value* into its op tables at
    import.~~

    **The prediction this test's old body carried paid out as written.** It said: *"the op
    vocabulary already carries the shape a fix would take — slot 19's dropper has
    `("C", "FG")`, a sentinel `draw_toolbar` resolves when it paints — so what is wanted is
    a `("C", "ROI")` beside it and not a rebuild of the tables."*
    [#539](https://github.com/aseeber/PyFiji/issues/539) is that sentence and nothing else:
    three tuples.

    Measured in both directions still, because the claim is still a split and the split just
    moved: no op list holds a *colour* for the ROI slots at all now, so there is nothing to
    go stale, and what a repaint draws is whatever `roi.get_color()` answers when `_icon`
    asks. Asserted at the pen rather than at the table — a `Painter` that records
    `set_color` is the only thing that can tell a resolved sentinel from a baked one.
    """
    yellow, red = (255, 255, 0), (255, 0, 0)
    assert roi_module.get_color() == yellow
    # the sentinel, in all three tables, and no literal colour beside it
    assert ("C", "ROI") in toolbar.TOOL_ICONS[7]
    assert ("C", "ROI") in toolbar.MULTI_POINT_ICON
    assert ("C", "ROI") in toolbar.SINGLE_POINT_ICON
    for ops in (toolbar.TOOL_ICONS[7], toolbar.MULTI_POINT_ICON,
                toolbar.SINGLE_POINT_ICON):
        assert ("C", yellow) not in ops and ("C", red) not in ops

    assert _colours_drawn(toolbar.TOOL_ICONS[7]).count(yellow) == 1
    roi_module.set_color(red)
    # the readers that follow, all three resolving the module global when they run
    assert roi_module.get_color() == red
    assert roi_module.Roi().color() == red
    assert roi_module.ROI_COLOR == red
    # and the three op lists, which now follow it too — one `("C", "ROI")` each
    assert _colours_drawn(toolbar.TOOL_ICONS[7]).count(red) == 1
    assert _colours_drawn(toolbar.SINGLE_POINT_ICON).count(red) == 1
    # five `drawPoint` calls, two ROI-colour dots each, one `("C", "ROI")` per call
    assert _colours_drawn(toolbar.MULTI_POINT_ICON).count(red) == 5
    assert toolbar.icon_ops(6) is toolbar.MULTI_POINT_ICON


# ===========================================================================
# 5. The Roi statics, and the group-names round trip nothing has re-driven
# ===========================================================================
def test_the_group_names_round_trip_is_the_arm_the_empty_cells_ruling_asks_for():
    """*"Drive the row with `group=1 name=foo` and assert prefs reads `+group.names=...` per
    Roi.java:1868-1870, which is the arm that proves the instrument was watching."*

    That re-drive needs a Fiji launch and this is what it looks like one layer down:
    `set_group_name` is the only thing that sets `groupNamesChanged`, `get_group_names` is the
    getter that flushes, and `save_group_names` is the one write in the class that reaches a
    preference at all. A name on group 3 and none on 1 or 2 gives `,,foo`, because a
    `None` entry is written as `""` and read back as `None`.

    The preference is session-scoped here (ADR 0011 rules writing the file out), so what is
    asserted is the value in force and not a line on disk.
    """
    assert prefs.get(prefs.GROUP_NAMES) is None
    assert roi_module.get_group_name(3) is None

    roi_module.set_group_name(3, "foo")
    assert roi_module.group_names == [None, None, "foo"]
    assert roi_module.group_names_changed

    assert roi_module.get_group_names() == ",,foo"
    assert prefs.get(prefs.GROUP_NAMES) == ",,foo"
    # the list is discarded on save, so the string is the truth afterwards
    assert roi_module.group_names is None
    assert roi_module.get_group_name(3) == "foo"
    assert roi_module.get_group_name(1) is None
    assert roi_module.get_group_name(2) is None


def test_group_zero_and_group_256_are_out_of_range_in_two_different_ways():
    """One class, one 1..255, and two range tests that disagree about what to do with a
    number outside it: `Roi.setGroupName` returns silently (`:1839-1840`) and
    `Roi.setDefaultGroup` throws (`:1811-1812`, on 0..255, which is a *different* range).

    So `"0 = no group"` — the string the dialog's name field carries for group 0 — can never
    be stored as a name, which is what makes `RoiDefaultsDialog:62-67`'s rename branch safe
    on a fresh session.

    `set_default_group`'s own range test used to be asserted through the **LUT** refusal for
    an in-range value. W1 built `get_group_color` (ADR 0017: no palette on disk means
    `ROI_COLOR` and a log line, never an invented colour), so 255 now runs all the way
    through `:1814` and what separates it from -1 and 256 is that those two never leave
    `:1811`. One failure, one name, and the in-range value answering is the other half.
    """
    roi_module.set_group_name(0, "0 = no group")
    roi_module.set_group_name(256, "past the end")
    assert roi_module.group_names is None
    assert not roi_module.group_names_changed

    for bad in (-1, 256):
        with pytest.raises(ValueError):
            roi_module.set_default_group(bad)
    roi_module._glasbey_lut = None
    roi_module.set_default_group(255)
    assert roi_module.get_default_group() == 255
    assert roi_module.group_color == roi_module.ROI_COLOR, "no Glasbey.lut on this machine"
    roi_module._glasbey_lut = None
    roi_module.set_default_group(0)
    assert roi_module.get_default_group() == 0


def test_a_group_above_zero_reads_the_glasbey_lut_and_group_zero_does_not():
    """`Roi.getGroupColor` is `ROIColor` for group 0 and the Glasbey LUT for anything else.

    ~~`ij.plugin.LutLoader.openLut`~~ was the absence this arm named until
    [#372](https://github.com/aseeber/PyFiji/issues/372) built it, and the three lines
    around the call — the `_glasbey_lut` cache, the lower-case retry, the *"LUT not found"*
    log — were what was left until W1 (batch 2026-12-09). ADR 0017 is why no colour is
    invented: the palette belongs to an *install*, so with no `luts/Glasbey.lut` on this
    machine the answer falls back to `ROI_COLOR` and says so in the log, and a test that
    wants a palette supplies one.
    """
    roi_module._glasbey_lut = None
    IJ.logs.clear()
    roi_module.set_default_group(0)
    assert roi_module.group_color == (255, 255, 0)
    assert IJ.logs == [], "group 0 never reaches the loader (:1903)"

    roi_module.set_default_group(7)
    assert roi_module.group_color == roi_module.ROI_COLOR
    assert len(IJ.logs) == 1
    assert IJ.logs[0].startswith("LUT not found: ")
    assert IJ.logs[0].endswith("glasbey.lut"), "the lower-case retry is the path logged"

    # With a palette in the cache the same call reads entry `group` out of it.
    roi_module._glasbey_lut = types.SimpleNamespace(
        palette=tuple((i, 255 - i, (i * 3) % 256) for i in range(256)))
    try:
        roi_module.set_default_group(7)
        assert roi_module.group_color == (7, 248, 21)
    finally:
        roi_module._glasbey_lut = None
        roi_module.default_group = 0


def test_the_stroke_width_clamp_is_what_makes_line_setwidth_unreachable():
    """`setDefaultStrokeWidth` clamps below at 0 and calls `Line.setWidth(1)` only for a
    value above 1 — so the named absence is unreachable from a dialog accepted at its own
    default, which is why it is a named absence and not a refusal.

    `resetDefaultHandleSize` is the third statement and is a memo clear that cannot change an
    answer: `getDefaultHandleSize` derives its size from `Prefs.getGuiScale()` alone, pinned
    at 1.0 by ADR 0001, so nothing here models `defaultHandleSize`. The source is the
    evidence — `defaultWidth` is assigned from the scale and never from this field.
    """
    roi_module.set_default_stroke_width(-3)
    assert roi_module.get_default_stroke_width() == 0.0
    roi_module.set_default_stroke_width(2.5)
    assert roi_module.get_default_stroke_width() == 2.5
    body = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
            / "ImageJ-1.54p" / "ij" / "gui" / "Roi.java").read_text()
    handle = body.split("public static int getDefaultHandleSize() {")[1].split("\n\t}")[0]
    assert "guiScale" in handle
    assert "defaultStrokeWidth" not in handle


# ===========================================================================
# 6. The dialog's own reads, and Colors' two statics
# ===========================================================================
def test_the_display_name_has_three_answers_where_Roi_getGroupName_has_two():
    """`_group_name` has three answers where `Roi.getGroupName` has two, so the name field is
    never empty — which is what makes `:63-64`'s *did the user type something different?*
    well defined."""
    assert rdd._group_name(0) == "0 = no group"
    assert rdd._group_name(4) == "unnamed"
    roi_module.set_group_name(4, "mito")
    assert rdd._group_name(4) == "mito"
    assert rdd._group_name(0) == "0 = no group"


def test_the_stroke_width_reaches_the_field_as_an_int_and_the_snapshot_keeps_the_cast():
    """`:20` is `(int)Roi.getDefaultStrokeWidth()`, so a session whose default is 1.5 opens
    this dialog on `1` — and `:36` restores the **cast** value on Cancel, not the 1.5 it
    replaced. Transcribed, and asserted because a snapshot of the uncast value would look
    more careful and be less faithful."""
    roi_module.set_default_stroke_width(1.5)
    gd, snapshot = rdd.roi_defaults_dialog()
    _names, _color, stroke_width, _group = snapshot
    assert stroke_width == 1
    assert gd.number_field[0].text == "1"


def test_the_choice_offers_ij1s_thirteen_names_in_ij1s_order():
    """`Colors.colors`, `Colors.java:14`, read off the source rather than retyped — the order
    is what `getNextChoice` reads back positionally and it is not alphabetical."""
    colors = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
              / "ImageJ-1.54p" / "ij" / "plugin" / "Colors.java").read_text()
    declared = colors.split("String[] colors = {")[1].split("}")[0]
    assert tuple(re.findall(r'"([a-z]+)"', declared)) == rdd.COLOR_NAMES
    gd, _snapshot = rdd.roi_defaults_dialog()
    assert tuple(gd.choice[0].items) == rdd.COLOR_NAMES
    assert gd.choice[0].items[gd.choice[0].selected] == "yellow"


def test_an_unnamed_colour_opens_this_dialog_on_yellow_and_accepting_it_changes_the_colour():
    """`Colors.getColorName` falls through all thirteen tests to its default (`:103`), and
    this dialog's default is `"yellow"` — so a teammate whose `roicolor` preference is an
    arbitrary hex sees `yellow` selected and OK writes yellow over it. ij1's, and not a
    simplification: the Choice has no way to show a fourteenth colour."""
    assert rdd.get_color_name((17, 34, 51), "yellow") == "yellow"
    assert rdd.get_color_name(None, "yellow") == "yellow"
    assert rdd.get_color_name((192, 192, 192), "yellow") == "lightgray"


def test_the_capitalised_table_is_selected_by_the_defaults_case_and_by_the_flag():
    """`Colors.getColorName`'s two overloads, both of them — and the second arrived with a
    reader rather than with a decision.

    ~~*the capitalised arm raises, and `"colors2" in str(exc.value)`*~~ — true from #302
    until [#623](https://github.com/aseeber/PyFiji/issues/623), whose `ij.plugin.Text` is the
    reader the refusal said the table would not have. What that refusal claimed is now
    asserted the other way round: the public overload derives the flag from the default's
    case (`Colors.java:82`) and the private one is handed it (`:88`), and
    `text.color_to_string2` needs the second because its default is `null` — which always
    derives *false* and could never reach `colors2` by derivation.

    `lightGray` and `darkGray` are the two entries that make this a table rather than a
    `capitalize()`, and they are asserted by position against `COLOR_NAMES` so the two
    tuples cannot drift out of step.
    """
    colors = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
              / "ImageJ-1.54p" / "ij" / "plugin" / "Colors.java").read_text()
    declared = colors.split("String[] colors2 = {")[1].split("}")[0]
    assert tuple(re.findall(r'"([A-Za-z]+)"', declared)) == rdd.COLORS2
    assert len(rdd.COLORS2) == len(rdd.COLOR_NAMES) == len(rdd.AWT_COLORS)
    assert rdd.COLORS2[rdd.COLOR_NAMES.index("lightgray")] == "lightGray"
    assert rdd.COLORS2[rdd.COLOR_NAMES.index("darkgray")] == "darkGray"
    # derived, by the public overload: the default's case decides the table
    assert rdd.get_color_name((255, 255, 0), "Yellow") == "Yellow"
    assert rdd.get_color_name((255, 255, 0), "yellow") == "yellow"
    # passed, by the private one: `null` default, capitalised answer
    assert rdd.get_color_name((255, 255, 0), None, capitalized=True) == "Yellow"
    assert rdd.get_color_name((255, 255, 0), None) == "yellow"
    # and an unnamed colour still falls through to the default, whichever table
    assert rdd.get_color_name((17, 34, 51), None, capitalized=True) is None


def test_getColor_is_a_substring_chain_and_the_grey_arm_is_nested():
    """`Colors.getColor` asks `name.contains(colors[i])` in a hand-picked order with
    `light`/`dark` **inside** the grey arm — a flat chain in `COLOR_NAMES` order would answer
    plain grey for `lightgray` and `darkgray`, two of the thirteen the Choice offers.

    The chain and a dictionary agree on every one of those thirteen and part on anything a
    macro sends, which is the divergence the transcription keeps: `lightblue` is blue.
    """
    for name in rdd.COLOR_NAMES:
        assert rdd.get_color(name, None) == rdd._awt(name), name
    assert rdd.get_color("grey", None) == rdd._awt("gray")
    assert rdd.get_color("lightgrey", None) == rdd._awt("lightgray")
    assert rdd.get_color("lightblue", None) == rdd._awt("blue")
    assert rdd.get_color("greyhound", None) == rdd._awt("gray")
    assert rdd.get_color("x", "fallback") == "fallback"
    assert rdd.get_color(None, "fallback") == "fallback"


# ===========================================================================
# 7. The class, against its own source
# ===========================================================================
def test_the_cancel_path_restores_four_things_and_not_the_changed_flag():
    """`:33-38`, transcribed and unreachable today — a click raises at `:32` and the macro arm
    is never cancelled. Two properties of it are worth keeping anyway.

    The restore is **four calls**, and `groupNamesChanged` is not one of them: a rename made
    and then cancelled leaves that flag set, so the next `Roi.getGroupNames()` from anywhere
    flushes the *restored* string back to the preference. That is ij1's, read off the source
    rather than inferred from the transcription — and then the transcription is read beside
    it, because a branch nothing can reach is a branch a later edit can quietly empty.
    """
    body = JAVA.split("if (gd.wasCanceled()) {")[1].split("return;")[0]
    assert body.count("Roi.set") == 4
    assert "groupNamesChanged" not in body
    mine = inspect.getsource(rdd.RoiDefaultsDialog.show_dialog)
    for call, ours in (("setGroupNames(groupNames)", "set_group_names(group_names)"),
                       ("setColor(color)", "set_color(color)"),
                       ("setDefaultStrokeWidth(strokeWidth)",
                        "set_default_stroke_width(stroke_width)"),
                       ("setDefaultGroup(group)", "set_default_group(group)")):
        assert call in body
        assert ours in mine, ours


def test_the_save_on_the_ok_path_is_guarded_by_the_rename_flag_alone():
    """`:40-41`. The row's one watched preference write happens exactly when a name was
    edited, which is why the reference's identity arm shows `prefs=-`."""
    tail = JAVA.split("return;\n\t\t}")[1]
    assert "if (nameChanges)" in tail
    assert "Roi.saveGroupNames();" in tail
    assert "nameChanges = true" in JAVA.split("dialogItemChanged")[1]


def test_the_listener_is_installed_before_the_dialog_is_shown():
    """`:31-32`, and the order is the whole of this class's shape: nothing is read after OK,
    so the listener *is* the writer and `addDialogListener` has to be in place before
    `showDialog`. `finalize_recording` calls only the first listener, so a second would be
    dead."""
    assert JAVA.index("gd.addDialogListener(this);") < JAVA.index("gd.showDialog();")
    gd, _snapshot = rdd.roi_defaults_dialog()
    dialog = rdd.RoiDefaultsDialog()
    gd.add_dialog_listener(dialog)
    assert gd.dialog_listeners == [dialog]


# ===========================================================================
# 8. The listener's lower half, and `Toolbar.repaintTool` — #539
# ===========================================================================
def test_the_statements_below_the_repaint_are_seventeen_lines_and_twelve_semicolons():
    """The count the retired `MENU_GAPS` sentence got wrong, derived off the pinned tree.

    That sentence said *"the eighteen statements below it"*. `:53-69` is **seventeen** lines;
    twelve of them end in a semicolon and the other two statements are the `if` at `:57` and
    the one at `:64`, which is fourteen statements and not eighteen. Derived here rather than
    retyped, because a hand count inside a refusal sentence is invisible to every ratchet in
    the tree — `claim_audit` reads the sentence for the *class* it names and never for its
    arithmetic.
    """
    lines = JAVA.split("\n")[52:69]                       # :53-69, 1-based inclusive
    assert len(lines) == 17
    assert lines[0].strip().startswith("Roi.setDefaultStrokeWidth(")
    assert lines[-1].strip() == "return true;"
    assert sum(1 for ln in lines if ln.rstrip().endswith(";")) == 12
    assert sum(1 for ln in lines if ln.strip().startswith("if (")) == 2


def test_get_string_fields_was_never_absent_and_the_listener_takes_element_zero():
    """The second correction the retired sentence carried: it named `gd.getStringFields()`
    among the things *"behind it and unwritten"*, and `GenericDialog.get_string_fields` had
    been built with the rest of the getter family.

    `:55-56` takes element 0 and casts it to `TextField`. This dialog has exactly one string
    field, so the index is not a search — asserted, because a dialog that grew a second one
    would make `[0]` a silent choice rather than the only one.
    """
    gd, _snapshot = rdd.roi_defaults_dialog()
    fields = gd.get_string_fields()
    assert len(fields) == 1
    assert fields[0].text == "0 = no group"
    assert "stringFields.get(0)" in JAVA


def test_repaint_tool_is_the_buttons_rectangle_and_the_null_arm_is_headless():
    """`Toolbar.repaintTool`, `Toolbar.java:1069-1081`, both arms.

    With no listener installed — ij1's `getInstance()==null`, which is `--headless` there and
    *no `MainWindow`* here — it returns having done nothing, and that is `:1071`'s `if`. With
    one, what crosses is `fill3DRect(g, x, 1, buttonWidth, buttonHeight-1)`'s rectangle
    (`:340`), computed from the tool **id** through `toolIndex` exactly as `drawButton`'s
    first statement does.

    The two tools this row repaints are the discriminating pair: ids 7 and 8 land on indices
    6 and 7, so a transcription that passed the id straight to `button_x` would paint the
    wand where the point tool is and the text tool where the wand is.
    """
    assert toolbar.repaint_listener is None
    assert toolbar.get_instance() is None
    toolbar.repaint_tool(toolbar.POINT)                   # :1070-1071, the quiet return

    seen = []
    toolbar.repaint_listener = lambda *rect: seen.append(rect)
    try:
        assert toolbar.get_instance() is not None
        toolbar.repaint_tool(toolbar.POINT)
        toolbar.repaint_tool(toolbar.WAND)
        toolbar.repaint_tool(toolbar.DROPPER)             # Toolbar.java:945's own caller
    finally:
        toolbar.repaint_listener = None
    assert seen == [(181, 1, 30, 30), (211, 1, 30, 30), (331, 1, 30, 30)]
    assert [toolbar.tool_index(t) for t in
            (toolbar.POINT, toolbar.WAND, toolbar.DROPPER)] == [6, 7, 11]


def test_the_rename_arm_runs_and_the_group_change_arm_is_the_rows_one_unbuilt_arm():
    """`:57-68`, both arms, which is everything the retired sentence left unwritten — and
    they do **not** both run.

    The `else` arm is a *rename*: the group is unchanged, the field's text differs from the
    display name, so `Roi.setGroupName` takes it and `nameChanges` goes true, which is the
    only thing that reaches `saveGroupNames` at `:40-41`. It runs — and **it cannot be
    reached by a macro at all**, which corrects `docs/wayfinder/empty-cells.tsv`'s asked-for
    re-drive (*"group=1 name=foo"*). `:63` is `nameField.getText()`, the **widget**, not
    `getNextString`; and `showDialog` under macro options is `dispose()` and nothing else
    (`GenericDialog.java:1509-1512`), so no options string ever reaches a `TextField`. A
    `name=` key in that re-drive would be read by nobody, the field would still hold
    `getGroupName(group)`, and `:64`'s comparison would be false. The only writer of this arm
    is a human typing, which is why the test types.

    The `if` arm is a *group change*, and `:58`'s `Roi.setDefaultGroup(group)` sets a colour
    as well as a number (`Roi.java:1814`) — `getGroupColor` above 0 is the **Glasbey LUT out
    of the install's `luts/` directory**, declared absent since
    [#302](https://github.com/aseeber/PyFiji/issues/302) and still declined on ADR 0017's
    line. So this row runs with an unbuilt arm in it, and the arm is unreachable from the
    row's own defaults: `default_group` starts at 0, so an options string that does not name
    `group=` — which is every click and the committed cell — takes the `else`.

    Asserted in that shape rather than hidden: the raise is the row's, not the library's,
    and a reader should find out here rather than from `tests/test_menu_marks.py`.
    """
    dialog = rdd.RoiDefaultsDialog()
    assert roi_module.get_default_group() == 0

    # the `else` arm, which is the one a click takes: group unchanged, name edited
    macro.set_options("color=yellow width=0 group=0 name=foo")
    gd, _snapshot = rdd.roi_defaults_dialog()
    gd.macro, gd.macro_options = True, macro.get_options()
    assert gd.get_string_fields()[0].text == "0 = no group"
    assert dialog.dialog_item_changed(gd, None) is True
    assert dialog.name_changes is False, (
        "group 0 is out of Roi.setGroupName's 1..255 range, so the write is dropped")

    roi_module.set_group_names(",,bar")
    roi_module.default_group = 3                   # already there; the `else` arm
    macro.set_options("color=yellow width=0 group=3 name=foo")
    gd2, _ = rdd.roi_defaults_dialog()
    gd2.macro, gd2.macro_options = True, macro.get_options()
    assert gd2.get_string_fields()[0].text == "bar"
    # `name=foo` in the options reaches nothing: `:63` reads the widget. The field still
    # holds `getGroupName(3)`, so the comparison is false and no rename happens.
    assert dialog.dialog_item_changed(gd2, None) is True
    assert dialog.name_changes is False
    assert roi_module.get_group_name(3) == "bar"
    # a human typing, which is the arm's only writer. A fresh dialog because the five read
    # indices advance per call — ij1 rewinds them in `notifyListeners` (`:1853`) and a
    # direct call does not.
    gd3, _ = rdd.roi_defaults_dialog()
    gd3.macro, gd3.macro_options = True, macro.get_options()
    gd3.get_string_fields()[0].text = "foo"
    assert dialog.dialog_item_changed(gd3, None) is True
    assert dialog.name_changes is True
    assert roi_module.get_group_name(3) == "foo"

    # the `if` arm, which needs a group this session is not already on
    roi_module.default_group = 0
    roi_module._glasbey_lut = None
    gd4, _ = rdd.roi_defaults_dialog()
    gd4.macro, gd4.macro_options = True, macro.get_options()
    # `Roi.getGroupColor` was this arm's one unbuilt line until W1 (batch 2026-12-09);
    # with no `Glasbey.lut` installed it now falls back to `ROI_COLOR` (ADR 0017).
    assert dialog.dialog_item_changed(gd4, None) is True
    assert roi_module.group_color == roi_module.ROI_COLOR

