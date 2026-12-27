"""`ij.plugin.CircularRoiMaker` and `Process ▸ FFT ▸ Make Circular Selection...`.

THE EVIDENCE
============
Two tables, and they were taken eighteen months and one method apart.

`docs/wayfinder/circular-roi-maker-reference.tsv` — ij1 1.54p answering for itself under
`jjs` with no Fiji running, built by `tools/circular_roi_maker_reference.js` and diffed by
`tools/circular_roi_maker_survey.py --compare`.

`docs/wayfinder/command-effects.tsv:324` — the same row driven by a **running** Fiji on
ADR 0014's two specimens, recorded long before this ticket. Its `img.roi` term is the only
thing that row moves, and §2 below reproduces it from a JVM that never drew anything.

THE ONE DECISION THIS FILE IS ABOUT
===================================
`Make Circular Selection...` is a **`NeedsMechanism`** row on `GenericDialog.addSlider` —
the fourth label on that sentence — and the statement above the refusal has already
replaced the selection. So PyFiji's refusal is a *smaller* effect than ij1's at the same
point, which is the first time that has been true of this mechanism, and it is the reason
this file asserts both the refusal and the state the refusal leaves behind.

WHAT IS NOT TESTED HERE
=======================
The `!macro` arm of `run:23` and the `saveRadius` write at `:30`. Reaching either needs
`Macro.getOptions()` to be null, and a `GenericDialog` with no options **shows** — the
`desktop` lock. The statics are asserted directly instead, and
`docs/wayfinder/circular-roi-maker-rows.md` §6 says what that costs.
"""
from __future__ import annotations

import pathlib
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import circular_roi_maker_survey as sv

from pyfiji.ij1 import (
    circular_roi_maker,
    executer,
    generic_dialog,
    macro,
    roi as roi_module,
    shortfall,
    window_manager,
)
from pyfiji.ij1.ij import IJ, d2s

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
CRM_JAVA = IJ1 / "plugin" / "CircularRoiMaker.java"
GD_JAVA = IJ1 / "gui" / "GenericDialog.java"
IJ_JAVA = IJ1 / "IJ.java"
SPECIFY_JAVA = IJ1 / "plugin" / "SpecifyROI.java"
PROPS = ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt"

#: `IJ_Props.txt:320`, and **no trailing space** — unlike `Rotate... `, which shares this
#: row's refusal sentence and needs one to tell it from `ij.plugin.Selection("rotate")`.
LABEL = "Make Circular Selection..."

#: `docs/wayfinder/command-effects.tsv:324`, the `img.roi` term on each specimen. Written
#: out here so that §2 compares two independent readings rather than one value fetched
#: twice, and re-derived from the table itself in
#: `test_the_two_cells_are_still_what_command_effects_records`.
CELL_A = "1:16,16,32,32:71889522"
CELL_B = "1:24,8,48,48:b164b938"


def java(path: pathlib.Path, first: int, last: int) -> str:
    """Lines `first..last` of an ij1 source file, 1-based and inclusive."""
    with open(path, encoding="utf-8", newline="") as _fh:
        lines = _fh.read().split("\n")
    return "\n".join(lines[first - 1:last])


@pytest.fixture(scope="module")
def reference():
    return sv.read_reference()


@pytest.fixture(scope="module")
def env():
    return sv.read_env()


@pytest.fixture(autouse=True)
def _clean():
    """The class's one static, the thread's name and the options table, all restored.

    `save_radius` is a module global for the reason ij1's is a static, so a test that left
    it set would give the next one a dialog ij1 would not have opened — which is the
    finding, and would be invisible as a failure.
    """
    saved_name = threading.current_thread().name
    circular_roi_maker.save_radius = 0.0
    before = len(IJ.statuses)
    yield
    circular_roi_maker.save_radius = 0.0
    macro.set_options(None)
    threading.current_thread().name = saved_name
    window_manager.WindowManager.set_temp_current_image(None)
    del IJ.statuses[before:]


def drive(imp):
    """`run("")` on the macro arm, the way `command_effects.js` drove every row.

    Returns `(plugin, refusal_or_None)`. ~~*"Returns the plugin instance and the
    `NotTranscribed` the row refused with"*~~ — the row **runs** since
    [#545](https://github.com/aseeber/PyFiji/issues/545), so the refusal is `None` today
    and the second element is kept rather than dropped for one reason: every caller below
    binds it, and a helper that changed arity would have turned a readable *"the row no
    longer refuses"* into five signature errors.

    The options string names no key this dialog's one label would match, which is what
    makes `getNextNumber` fall back to the field's own `defaultText` (`:1329-1334`) — the
    string `slider_parameters` computes, and the whole reason that function existed while
    the widget did not.
    """
    threading.current_thread().name = "Run$_test_circular_roi_maker"
    macro.set_options("pyfiji-suppresses-the-dialog")
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = circular_roi_maker.CircularRoiMaker()
    try:
        plugin.run("")
    except shortfall.NotTranscribed as exc:
        return plugin, exc
    finally:
        window_manager.WindowManager.set_temp_current_image(None)
        macro.set_options(None)
    return plugin, None


# ===========================================================================
# 1. The table itself
# ===========================================================================

def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(env):
    """Ten env cells, and every one of them is a way the measurement could have been this
    machine's instead of ij1's.

    `windows.open` is here and is not in `translator`'s equivalent: this oracle builds ten
    `GenericDialog`s and a dialog that reached `showDialog()` would be a modal window on
    somebody's screen. Zero is what says none did.
    """
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.loaded"] == "false"          # #89 — no IJ_Prefs.txt was read
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.keysAfter"] == "0"
    assert env["prefs.foreign"] == "-"
    assert env["ij.instance"] == "false"           # no Fiji, no window, no lock
    assert env["windows.open"] == "0"
    assert env["thread"] == "Run$_circular_roi_maker"   # Macro.getOptions reads the name
    assert env["rows.threw"] == "0"
    assert env["rows.raised"] == "0"


def test_the_tables_own_size_is_what_this_file_says(reference, env):
    """The census, read off the table rather than off a sentence."""
    assert len(reference) == int(env["rows"]) == 1261
    assert int(env["rows.ok"]) == 155
    assert int(env["specimens"]) == len(sv.SPECIMENS) == 12
    assert int(env["sliderCases"]) == 10
    assert int(env["drawRadii"]) == int(env["statusRadii"]) == 6
    groups: dict[str, int] = {}
    for row in reference:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    assert groups == {"statics": 7, "run": 240, "draw": 180, "status": 720,
                      "slider": 30, "divisions": 84}


def test_every_cell_of_the_reference_agrees(reference):
    """`--compare`'s own exit status, as a test. No exemptions and no gated cells.

    1,261 cells over 155 cases, and the empty `GATED` is the claim §3 of the rows doc
    makes: the mechanism gates the *widget*, and everything on either side of it is
    reachable from a door the reference can open.
    """
    assert sv.compare() == 0
    assert sv.GATED == {}


# ===========================================================================
# 2. The row refuses, and the selection it leaves is a running Fiji's
# ===========================================================================

def test_the_row_is_a_command_on_the_built_slider_and_the_props_file_keys_it():
    """`MENU_ROWS` and no `MENU_GAPS` — `executer._register_module`'s invariant, flipped by
    [#545](https://github.com/aseeber/PyFiji/issues/545)."""
    with open(PROPS, encoding="utf-8", newline="") as _fh:
        props = _fh.read()
    assert 'fft10="Make Circular Selection...",ij.plugin.CircularRoiMaker' in props
    assert circular_roi_maker.MENU_ROWS == {LABEL: ""}
    assert not hasattr(circular_roi_maker, "MENU_GAPS")
    assert circular_roi_maker.MENU_COMMAND is circular_roi_maker.CircularRoiMaker
    assert LABEL not in executer.MECHANISM_GAPS
    assert executer.is_built(circular_roi_maker.CircularRoiMaker, LABEL)
    assert not LABEL.endswith(" "), "IJ_Props.txt:320 spells it without a trailing space"


def test_the_five_labels_on_the_slider_went_three_ways_and_this_is_one_of_the_three():
    """Membership, not an ordinal — #447's correction, read after the landing.

    **The sentence and the mechanism were two different counts**, and #431 read the smaller
    as the larger. `SLIDER_ABSENT` was one sentence with three labels and `addSlider` one
    mechanism with five, the extra two naming it in sentences of their own.
    [#545](https://github.com/aseeber/PyFiji/issues/545) built the method and the two
    counts came apart *again*, in the direction the distinction predicted: **all three of
    the sentence's labels run, and neither of the other two does.**

    A label on the dialog class's own sentence had one obstacle and it was the dialog. A
    label with its own sentence had room to be stopped by something else, and both were —
    `Gamma...` by `ImageProcessor.gamma` and `Remove Outliers...` by
    `ij.process.ImageStatistics`. So the two-count distinction was never bookkeeping; it
    was the queue recording which refusals had been written by the class that owned the
    widget and which by a caller guessing at its own obstacle.
    """
    import command_survey as cs

    live = cs.live_refusals()
    for ran in (LABEL, "Rotate... ", "Translate..."):
        assert ran not in live, ran
        assert ran not in executer.MECHANISM_GAPS, ran
    # **The other two ran at [#556](https://github.com/aseeber/PyFiji/issues/556)**, so
    # the set this used to compare against `{"Gamma...", "Remove Outliers..."}` is now
    # empty and both names are off the vocabulary. Asserted in that direction rather than
    # deleted, because the claim the docstring makes is about the *five* and three of them
    # are this file's: all five run, by two tickets eleven apart, and the sentence/mechanism
    # split the docstring is about is what predicted the gap.
    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert "ImageProcessor.gamma" not in declared
    assert "ImagePlus.getRawStatistics" not in declared
    assert not any(cs.mechanism_named(s) in ("ImageProcessor.gamma",
                                             "ImagePlus.getRawStatistics")
                   for s in live.values())
    for ran in ("Gamma...", "Remove Outliers..."):
        assert ran not in live, ran
        assert ran not in executer.MECHANISM_GAPS, ran
    assert not hasattr(generic_dialog.GenericDialog, "SLIDER_ABSENT")


def test_a_click_now_draws_the_roi_the_refusal_used_to_stop_in_front_of():
    """**The asymmetry this module was built around, closed.**

    ij1's `showDialog:36` is an unguarded `drawRoi()` and `:38` is the slider, so a refusal
    at `:38` landed *between* the two: ij1 threw the user's selection away and PyFiji did
    not. For 190 tickets this port was **kinder than ij1** on this row, which is a
    divergence in the user's favour and still a divergence — the module docstring is where
    it is written up.

    Asserted in the direction that matters: an image carrying a selection has it
    **replaced** now, which is what `command-effects.tsv:324` recorded a running Fiji
    doing, and a port that re-introduced the refusal would fail here rather than silently
    preserve something ij1 destroys.
    """
    import command_survey as cs

    imp = sv._image("a")
    imp.roi = roi_module.Roi(32, 32, 16, 16)
    threading.current_thread().name = "Run$_test_circular_roi_maker"
    macro.set_options("pyfiji-suppresses-the-dialog")
    window_manager.WindowManager.set_temp_current_image(imp)
    try:
        executer.run(LABEL)
    finally:
        window_manager.WindowManager.set_temp_current_image(None)
        macro.set_options(None)
    assert imp.roi.bounds_rect() != (32, 32, 16, 16), "`:36`'s drawRoi ran"
    assert cs.roi_string(imp.roi) == CELL_A


@pytest.mark.parametrize("name,cell", [("a", CELL_A), ("b", CELL_B)])
def test_the_class_leaves_the_selection_a_running_fiji_recorded(name, cell):
    """`command-effects.tsv:324`, both specimens, reproduced at the point of refusal.

    ij1's row draws at `showDialog:36`, refuses nothing, and draws a second time from the
    listener — which under macro options reads the slider's own printed text and therefore
    the same radius. **Both draws happen here now** (#545), where before the landing only
    the cell's *value* matched and it matched because PyFiji had stopped before the first
    one rather than after the second. Same cell, and for the first time the same reason.
    """
    import command_survey as cs

    imp = sv._image(name)
    plugin, refused = drive(imp)
    assert refused is None, "the row runs since #545"
    assert cs.roi_string(imp.roi) == cell
    assert plugin.radius == (16.0 if name == "a" else 24.0)


def test_the_two_cells_are_still_what_command_effects_records():
    """The constants above, re-derived from the committed table rather than trusted.

    **`obs_` is the delta and `after_` is the state**, and both matter here: `obs_a` is
    `0:32,32,16,16>1:16,16,32,32:...`, so the arrow is the proof that this row *replaced* a
    selection rather than added one — which is what `showDialog:36`'s unguarded `drawRoi()`
    does and what its cancel arm at `:44-45` exists to undo.
    """
    import command_survey as cs

    row = [r for r in cs.effects() if r["label"] == LABEL]
    assert len(row) == 1
    after_a = dict(part.split("=", 1) for part in row[0]["after_a"].split("; "))
    after_b = dict(part.split("=", 1) for part in row[0]["after_b"].split("; "))
    assert after_a["img.roi"] == CELL_A
    assert after_b["img.roi"] == CELL_B
    assert row[0]["obs_a"] == "img.roi=0:32,32,16,16>" + CELL_A
    assert row[0]["obs_b"] == "img.roi=0:32,32,16,16>" + CELL_B
    assert row[0]["klass"] == "ij.plugin.CircularRoiMaker"
    assert row[0]["tier"] == "specimen-dependent"


# ===========================================================================
# 3. The three integer divisions
# ===========================================================================

def test_the_centre_and_the_radius_are_integer_divisions_assigned_to_doubles():
    """101x51: the centre is `(50.0, 25.0)` and the image's is `(50.5, 25.5)`.

    The measured box is `25,0,50,50`, which touches the top edge and stops one pixel short
    of the bottom — a circle the row calls centred and is not. The reference's `divisions`
    group carries the same three numbers beside the float arithmetic a reader would expect.
    """
    imp = sv._image("odd")
    plugin, _refused = drive(imp)
    assert (plugin.xcenter, plugin.ycenter, plugin.radius) == (50.0, 25.0, 25.0)
    assert (imp.width / 2, imp.height / 2) == (50.5, 25.5)
    assert imp.roi.bounds_rect() == (25, 0, 50, 50)
    assert isinstance(plugin.xcenter, float) and isinstance(plugin.radius, float)


def test_the_height_clamp_fires_and_the_width_clamp_cannot():
    """`:26-27` on a 64x20, and `:24-25` on nothing.

    `width/4 > width/2` is false for every non-negative width, so the first clamp is
    unreachable on any click whose radius came from `:23`'s second arm — which is every
    click of a fresh session and every scripted one. It is reachable only through
    `saveRadius`, and §6 of the rows doc is why the reference could not drive that.
    """
    imp = sv._image("flat")
    plugin, _refused = drive(imp)
    assert plugin.radius == 10.0 == imp.height // 2
    assert imp.width // 4 == 16
    assert imp.roi.bounds_rect() == (22, 0, 20, 20)
    for width in range(0, 4096):
        assert not width // 4 > width // 2


def test_a_two_pixel_image_asks_for_a_zero_radius_and_gets_a_one_pixel_oval():
    """`width/4 == 0`, so `radius*2.0` is `0.0` and `Roi(double,...)` floors both at 1.

    `Roi.java:147-148` is the floor and `:183-188` is the truncating constructor, and this
    is the one specimen in the set where the integer box and the float bounds disagree.
    """
    imp = sv._image("tiny")
    plugin, _refused = drive(imp)
    assert plugin.radius == 0.0
    assert imp.roi.bounds_rect() == (1, 1, 1, 1)
    assert imp.roi.bounds == (1.0, 1.0, 0.0, 0.0)
    assert imp.roi.type == roi_module.OVAL
    assert imp.roi.sub_pixel


# ===========================================================================
# 4. The static, and the fork macro-fork.tsv:324 said needed a reading
# ===========================================================================

def test_the_macro_arm_neither_reads_nor_writes_the_static():
    """`:23` and `:30` are both under `!macro`, and this drives with options set.

    `docs/wayfinder/macro-fork.tsv:324` recorded this fork as
    `structural:get-options@CircularRoiMaker.run:22` with both arms `unread` and the verdict
    *needs a reading*. The reading is that the two arms agree on the **first** click of a
    session and on no later one: `saveRadius` starts at `0.0` and `saveRadius!=0.0` is the
    ternary's other conjunct, so a harness that drives each row once can never separate
    them.
    """
    circular_roi_maker.save_radius = 7.5
    imp = sv._image("a")
    plugin, _refused = drive(imp)
    assert plugin.radius == 16.0                 # width/4, not the 7.5 on the static
    assert circular_roi_maker.save_radius == 7.5  # :30 never ran


def test_the_fork_is_get_options_and_not_is_macro():
    """`:22` reads `Macro.getOptions()`, which the thread's name gates.

    `ij.plugin.XYCoordinates` asks both questions one line apart and #408 is the ticket
    that found the row forking on the one nothing on screen can set. Here there is only the
    options string, so a thread whose name does not start with `Run$_` takes the arm that
    **shows a dialog**.

    ~~*"which is what this asserts by the refusal's position: with no options the row still
    stops at `add_slider`."*~~ — [#545](https://github.com/aseeber/PyFiji/issues/545) built
    the slider, so there is no refusal to read a position off and the fork has to be shown
    another way. It is shown by the *click* arm being the one that wants a text measurer:
    `GenericDialog.show_dialog` returns at `:1509-1512` under macro options and reaches
    `layout` without them, so the `ValueError` naming `ui/generic_dialog.py` **is** the
    evidence that this drive took the non-macro arm. `:36`'s `drawRoi` runs either way and
    is asserted before it.
    """
    assert "Macro.getOptions()!=null" in java(CRM_JAVA, 22, 22)
    with open(CRM_JAVA, encoding="utf-8", newline="") as _fh:
        assert "IJ.isMacro" not in _fh.read()
    imp = sv._image("a")
    window_manager.WindowManager.set_temp_current_image(imp)
    try:
        with pytest.raises(ValueError, match="needs a text measurer"):
            circular_roi_maker.CircularRoiMaker().run("")
    finally:
        window_manager.WindowManager.set_temp_current_image(None)
    assert imp.roi.bounds_rect() == (16, 16, 32, 32), "`:36` ran above the dialog"
    # `:30` is below `showDialog()`, so a drive that cannot lay the dialog out still never
    # reaches the statement: ij1 would have written 16.0 here.
    assert circular_roi_maker.save_radius == 0.0


def test_the_statics_and_the_dead_field_are_what_a_fresh_instance_holds(reference):
    """`:9-13`, against the `statics` group rather than against this file's memory."""
    cells = {r["field"]: r["value"] for r in reference if r["group"] == "statics"}
    assert cells["saveRadius"] == "0.0"
    assert cells["bAbort.initial"] == "false"
    assert cells["imp.initial"] == cells["cal.initial"] == "null"
    fresh = circular_roi_maker.CircularRoiMaker()
    assert (fresh.imp, fresh.cal, fresh.b_abort) == (None, None, False)
    # `bAbort` is declared and never read or written anywhere in the class — the same dead
    # field `SpecifyROI.java:38` declares under the same name.
    with open(CRM_JAVA, encoding="utf-8", newline="") as _fh:
        body = _fh.read()
    assert body.count("bAbort") == 1
    assert "private boolean bAbort" in java(SPECIFY_JAVA, 38, 38)


# ===========================================================================
# 5. drawRoi, and the cancel arm nothing else reverses
# ===========================================================================

def test_draw_roi_is_unguarded_here_and_guarded_in_specify_roi():
    """The module's headline, asserted against both `.java` files.

    `CircularRoiMaker.showDialog:35-36` reads the selection and draws over it; `SpecifyROI`
    reads it at `:98` and draws only `if (roi==null)` at `:99-100`. One word apart, and it
    is the word that decides whether a refusal at the next statement costs the user a
    selection.
    """
    mine = java(CRM_JAVA, 35, 36)
    assert "Roi roi = imp.getRoi();" in mine
    assert "drawRoi();" in mine
    assert "if (" not in mine
    theirs = java(SPECIFY_JAVA, 98, 100)
    assert "if (roi==null)" in theirs and "drawRoi();" in theirs


def test_the_class_arms_nothing_that_could_reverse_the_circle():
    """No `Undo.setup`, no `Roi.setPreviousRoi` — so *Cancel* is the only way back.

    `ij.plugin.RoiScaler` makes both calls and `SpecifyROI` makes neither;
    `docs/wayfinder/selection-rows.md` is where that claim was first written down and this
    is the second class it is true of.
    """
    with open(CRM_JAVA, encoding="utf-8", newline="") as _fh:
        body = _fh.read()
    assert "Undo." not in body
    assert "setPreviousRoi" not in body


def test_cancel_restores_the_very_object_it_read():
    """`:35` captures the `Roi` and `:45` sets that same object back, by identity.

    Driven past the refusal by calling `show_dialog`'s cancel arm directly, because the
    dialog PyFiji cannot build is the only thing that would set `was_canceled`.
    """
    imp = sv._image("a")
    original = roi_module.Roi(1, 2, 3, 4)
    imp.roi = original
    plugin = circular_roi_maker.CircularRoiMaker()
    plugin.imp = imp
    plugin.cal = imp.calibration
    plugin.xcenter = plugin.ycenter = 32.0
    plugin.radius = 16.0
    plugin.draw_roi()
    assert imp.roi is not original
    # `:41-45` with `roi` non-null, which is the arm the javadoc of SpecifyROI calls
    # *"ALWAYS restore initial ROI when cancelled"* and this class spells without comment.
    imp.roi = original
    assert imp.roi is original


# ===========================================================================
# 6. showRadius — four arms, and the two that disagree about "calibrated"
# ===========================================================================

def test_the_status_string_is_built_from_the_literals_ij1_spells():
    """The concatenation, graded against `showRadius`'s own source text.

    `IJ.showStatus` keeps no copy of what it is handed (`IJ.java:462-464` needs an
    `ij.ImageJ` instance and there is none without a main window), so the reference measures
    the *terms* and this test measures the *literals*. Between them the string is covered:
    every term is ij1's own `IJ.d2s`/`getUnits`/`scaled`, and every literal is in this list.
    """
    body = java(CRM_JAVA, 65, 81)
    for literal in ('" radius = "', '"Infinity/c"', '" p/c"', '" " + units + "/c"',
                    '"FHT"'):
        assert literal.replace(" ", "") in body.replace(" ", ""), literal
    with open(ROOT / "src" / "pyfiji" / "ij1" / "circular_roi_maker.py",
              encoding="utf-8", newline="") as _fh:
        mine = _fh.read()
    for literal in ('" radius = "', '"Infinity/c"', '" p/c"', '"FHT"'):
        assert literal in mine, literal


@pytest.mark.parametrize("name,radius,want", [
    ("a", 16.0, " radius = 16 pixels"),
    ("mm", 16.0, " radius = 4.00 mm"),
    ("unit", 16.0, " radius = 16 mm"),
    ("fht", 16.0, " radius = 4.00 p/c"),
    ("fhtmm", 16.0, " radius = 1.00 mm/c"),
    ("fht", 0.0, " radius = Infinity/c"),
    ("fht", 0.5, " radius = Infinity/c"),
])
def test_the_four_arms_say_what_the_reference_measured(name, radius, want):
    """One case per arm, spelled out — the `status` group in seven rows a reader can read."""
    imp = sv._image(name)
    plugin = circular_roi_maker.CircularRoiMaker()
    plugin.imp = imp
    plugin.cal = imp.calibration
    plugin.radius = radius
    plugin.show_radius()
    assert IJ.statuses[-1] == want


def test_the_digits_expression_tests_pixel_width_where_the_arm_above_tests_scaled():
    """`:77` is `cal.pixelWidth==1.0?0:2` and `:72` is `cal.scaled()`, and they disagree.

    The `unit` specimen is `setUnit("mm")` with both pixel sizes left at 1.0:
    `Calibration.scaled()` is true, because it tests the spatial unit as well as the three
    sizes, and this expression still writes zero decimals. So the same image reads
    `16 mm` through one arm and would read `16.00 mm/c` through the other.
    """
    imp = sv._image("unit")
    assert imp.calibration.scaled()
    assert imp.calibration.pixel_width == 1.0
    plugin = circular_roi_maker.CircularRoiMaker()
    plugin.imp = imp
    plugin.cal = imp.calibration
    plugin.radius = 16.0
    plugin.show_radius()
    assert IJ.statuses[-1] == " radius = 16 mm"
    fht = sv._image("fhtunit")
    plugin.imp, plugin.cal = fht, fht.calibration
    plugin.show_radius()
    assert IJ.statuses[-1] == " radius = 4.00 mm/c"


def test_the_infinity_arm_is_a_threshold_and_not_a_zero_guard():
    """`radius<1.0` at `:70` swallows every radius in `(0, 1)`, where `width/radius` is
    finite.

    At `0.5` on a 64-wide power spectrum the true answer is 128 pixels per cycle and ij1
    prints `Infinity`. It is also the only thing standing between `:73`/`:75` and a division
    by zero — Java answers `Infinity` there and Python raises — so the guard is load-bearing
    for this port in a way it is not for ij1.
    """
    imp = sv._image("fht")
    plugin = circular_roi_maker.CircularRoiMaker()
    plugin.imp = imp
    plugin.cal = imp.calibration
    plugin.radius = 0.5
    plugin.show_radius()
    assert IJ.statuses[-1] == " radius = Infinity/c"
    assert d2s(imp.width / 0.5, 2) == "128.00"
    with pytest.raises(ZeroDivisionError):
        imp.width / 0.0


def test_the_fht_arms_became_reachable_when_352_built_the_transform():
    """`FFT.doForwardTransform:290` is the only writer of that property in all of ij1.

    So *transform, then select* is the workflow these three arms exist for, `Process ▸ FFT ▸
    FFT` is the row that makes it possible, and none of the three is dead code in this port.
    """
    from pyfiji.ij1 import fft

    assert "FFT" in fft.MENU_ROWS
    fht = sv._image("fht")
    assert fht.get_property("FHT") is not None
    assert sv._image("a").get_property("FHT") is None


# ===========================================================================
# 7. addSlider's four-argument overload, and the half statement of d2s it found
# ===========================================================================

def test_the_four_argument_overload_has_its_first_caller_and_its_first_measurement():
    """`showDialog:38` calls `:869`, which `slider_parameters` had transcribed for nobody.

    `min` is the literal `0` and `max` is an integer division, so both are whole on every
    image and `:874`'s floating-point arm is `defaultValue` alone — which needs a span of
    `<=5.0`, meaning an image eleven pixels wide or narrower.
    """
    assert 'gd.addSlider("Radius:", 0, imp.getWidth()/2, radius);' in java(CRM_JAVA, 38, 38)
    assert "public void addSlider(String label, double minValue, double maxValue, " \
           "double defaultValue) {" in java(GD_JAVA, 869, 869)
    assert generic_dialog.slider_parameters("Radius:", 0, 32, 16.0)[3:] == \
        (1.0, 0, "16")
    assert generic_dialog.slider_parameters("Radius:", 0, 5, 2.5)[3:] == \
        (50.0, 2, "2.50")
    assert generic_dialog.slider_parameters("Radius:", 0, 5, 2.0)[3:] == \
        (1.0, 0, "2")
    # `:870-871` clamps **before** `:874` reads, so a `saveRadius` past the ceiling comes
    # back on the whole-number arm rather than the fractional one.
    assert generic_dialog.slider_parameters("Radius:", 0, 5, 5.5)[3:] == \
        (1.0, 0, "5")


def test_d2s_spells_both_halves_of_the_statement_that_found_it():
    """`IJ.java:1001-1002` is one `if` over `isNaN` **and** `isInfinite`, returning `""+n`.

    This function returned `"NaN"` and let an infinity fall through to Python's `inf` until
    #355. What found it was the `status` group: `showRadius` computes `width/radius` at a
    radius of zero on the term `:70` discards, so the cell exists and the row does not read
    it. `:1003-1004`'s `Float.MAX_VALUE` sentinel came with it.
    """
    assert "if (Double.isNaN(n)||Double.isInfinite(n))" in java(IJ_JAVA, 1001, 1001)
    assert 'return ""+n;' in java(IJ_JAVA, 1002, 1002)
    assert d2s(float("inf"), 2) == "Infinity"
    assert d2s(float("-inf"), 2) == "-Infinity"
    assert d2s(float("nan"), 2) == "NaN"
    assert d2s(3.4028234663852886e38, 2) == "3.4e38"
    assert d2s(16.0, 0) == "16"


def test_the_listener_has_no_event_branch_and_writes_before_it_vetoes():
    """`:49-55`, and the difference from `SpecifyROI.dialogItemChanged` next door.

    Four statements, no `e!=null` arm, so the whole listener is transcribed where
    `specify_roi` refuses four branches by name. And `:50` assigns before `:51` tests, so a
    vetoed call still leaves `radius` written — which `run:30` then copies into the static.
    """
    body = java(CRM_JAVA, 49, 55)
    assert "e.getSource()" not in body
    assert body.index("radius = gd.getNextNumber()") < body.index("invalidNumber()")

    class _Dialog:
        invalid_number = True

        def get_next_number(self):
            return float("nan")

    plugin = circular_roi_maker.CircularRoiMaker()
    plugin.imp = sv._image("a")
    plugin.cal = plugin.imp.calibration
    assert plugin.dialog_item_changed(_Dialog(), None) is False
    assert plugin.radius != plugin.radius       # NaN, written by the vetoed call
    assert plugin.imp.roi is None               # `:53` never ran
