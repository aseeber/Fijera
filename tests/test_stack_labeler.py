"""`ij.plugin.filter.StackLabeler` and `Image ▸ Stacks ▸ Label...`.

THE EVIDENCE
============
Two tables, and they were taken by different instruments.

`docs/wayfinder/stack-labeler-reference.tsv` — ij1 1.54p answering for itself under `jjs`
with no Fiji running, built by `tools/stack_labeler_reference.js` and diffed by
`tools/stack_labeler_survey.py --compare`.

`docs/wayfinder/command-effects.tsv:191` — the same row driven by a **running** Fiji on ADR
0014's two specimens, recorded long before this ticket. It is the only place in this
repository that says what the row *does*: both specimens' `img.px` moved, so both took the
`ip.drawString` arm, and both wrote `.label.format=0` into the preference file.

THE ONE DECISION THIS FILE IS ABOUT
===================================
`Label...` is a **`NeedsMechanism`** row on `java.awt.Graphics2D's own rasterisation`, and
the statement it stops at is `dialogItemChanged:158`'s `ip.getStringWidth(...)` — a
**measurement**, ninety-one lines above the `drawString` a reader of this class would expect.
`ImageProcessor.getStringWidth` takes the larger of a metric sum and the inked box of a
rasterised `GlyphVector`, and §6 below is that claim as a count off the reference rather than
as a reading of the source.

WHAT IS NOT TESTED HERE
=======================
The `useTextToolFont` arm of `:150-151` and the overlay arm of `:220-243`. Both are below the
refusal on every input, and reaching either needs a dialog a user can tick — the `desktop`
lock. `stack_labeler.NOT_TRANSCRIBED` names both and §8 asserts that it does.
"""
from __future__ import annotations

import csv
import pathlib
import re
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import stack_labeler_survey as sv  # noqa: E402

from pyfiji.ij1 import (  # noqa: E402
    executer, generic_dialog, image_stack, macro, prefs, shortfall, stack_labeler,
    window_manager,
)
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.roi import Roi  # noqa: E402

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
SL_JAVA = IJ1 / "plugin" / "filter" / "StackLabeler.java"
IP_JAVA = IJ1 / "process" / "ImageProcessor.java"
STACK_JAVA = IJ1 / "ImageStack.java"
IJ_JAVA = IJ1 / "IJ.java"
PROPS = ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt"
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
MACRO_FORK = ROOT / "docs" / "wayfinder" / "macro-fork.tsv"

#: `IJ_Props.txt:162`, `stacks16` — and **no trailing space**. There is no homonym anywhere in
#: the props file to disambiguate it from, unlike `Rotate... ` one submenu over.
LABEL = "Label..."

#: `command_survey.MECHANISM_NAMES`' entry this row's sentence resolves to. #335 named it for
#: `Image ▸ Color ▸ Show LUT`; this is the row that reaches it through a *measurement*.
MECHANISM = "java.awt.Graphics2D's own rasterisation"


def java(path, first, last):
    """A 1-based inclusive line slice of an ij1 source file."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[first - 1:last])


@pytest.fixture(scope="module")
def reference():
    return sv.read_reference()


@pytest.fixture(scope="module")
def env():
    return sv.read_env()


@pytest.fixture(autouse=True)
def _clean():
    """Every static this row writes, put back — and the thread, the options and the log.

    `stack_labeler.reset` is the module's own door and is what the survey uses; the three
    around it are the ambient state a drive borrows. `IJ.logs` is truncated rather than
    cleared, because the refusal this row makes is *logged* rather than raised and a test
    that left its entry behind would make the next one's tail ambiguous.
    """
    name = threading.current_thread().name
    running = IJ.macro_running()
    logs = len(IJ.logs)
    yield
    stack_labeler.reset()
    macro.set_options(None)
    IJ.set_macro_running(running)
    window_manager.WindowManager.set_temp_current_image(None)
    threading.current_thread().name = name
    del IJ.logs[logs:]


def drive(specimen, options, running=False):
    """One `show_dialog` under macro options, and what it left behind.

    Returns `(plugin, logged)`. The refusal does **not** come out of `show_dialog` — see §3 —
    so the caller gets the log lines instead.
    """
    imp = sv._image(specimen)
    threading.current_thread().name = "Run$_test_stack_labeler"
    macro.set_options(options)
    IJ.set_macro_running(running)
    window_manager.WindowManager.set_temp_current_image(imp)
    before = len(IJ.logs)
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    plugin.show_dialog(imp, "Label", None)
    return plugin, list(IJ.logs[before:])


def effects_row():
    """`docs/wayfinder/command-effects.tsv`'s row for this label, as a dict."""
    with EFFECTS.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["label"] == LABEL:
                return row
    raise AssertionError(f"{LABEL} is not in command-effects.tsv")


# ===========================================================================
# 1. The table itself
# ===========================================================================

def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(env):
    """The provenance cells, and **two of them are this row's own**.

    `prefs.loaded` is read off `prefs.keysBefore` rather than off the table at exit, because
    `StackLabeler.java:14` reads `.label.format` at class load and `:164` writes it — a
    witness taken afterwards would have fired on the oracle's own write and called it this
    machine's `IJ_Prefs.txt` arriving. `prefs.foreign` is the second half: every case removes
    the key in a `finally`, and a run that left one is refused by `--measure`.
    """
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.loaded"] == "false"
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.foreign"] == "-"
    assert env["ij.instance"] == "false"
    assert env["windows.open"] == "0"
    assert env["thread"] == "Run$_stack_labeler"
    assert env["rows.threw"] == "0"
    # The `macroarm` group sets `IJ.macroRunning` by reflection; this is what says it put it
    # back. A run that did not would leave every later group on the wrong arm.
    assert env["macroRunning.initial"] == env["macroRunning.final"] == "false"


def test_the_tables_own_size_is_what_this_file_says(reference, env):
    """3,060 cells over 761 cases, and the per-group census.

    A hand count here would go stale the first time a case is added, so both halves are read
    off the table and the env row is the third opinion.
    """
    assert len(reference) == 3060
    assert env["rows"] == "3060"
    assert int(env["rows.ok"]) + int(env["rows.raised"]) == 761
    census: dict[str, int] = {}
    for row in reference:
        census[row["group"]] = census.get(row["group"], 0) + 1
    assert census == {"statics": 18, "setup": 144, "seed": 35, "macroarm": 150,
                      "range": 21, "listener": 361, "strings": 576, "pad": 54,
                      "index": 429, "width": 1248, "label": 24}
    assert len(sv.SPECIMENS) == int(env["specimens"]) == 12


def test_every_cell_the_port_can_answer_agrees(reference):
    """`--compare` is 0, and **the gate is four reasons and not one**.

    1,305 of 3,060 cells are gated: the whole `width` group, which *is* the refusal, and three
    single fields of `listener` that `dialogItemChanged` assigns at or below `:158`. Everything
    else — 1,755 cells — is compared and agrees.
    """
    assert sv.compare() == 0
    assert set(sv.GATED) == {"width"}
    assert set(sv.GATED_FIELDS) == {"listener.maxWidth", "listener.fieldWidth",
                                    "listener.prefs.labelFormat"}
    width = sum(1 for r in reference if r["group"] == "width")
    listener_cases = len({(r["specimen"], r["state"]) for r in reference
                          if r["group"] == "listener"})
    assert width + 3 * listener_cases == 1305


# ===========================================================================
# 2. The row is a mechanism gap, and the mechanism is a measurement
# ===========================================================================

def test_the_row_is_a_mechanism_gap_and_the_props_file_keys_it():
    import command_survey as cs

    assert stack_labeler.MENU_GAPS == {LABEL: stack_labeler.NOT_TRANSCRIBED["width"]}
    assert not hasattr(stack_labeler, "MENU_ROWS")
    assert not hasattr(stack_labeler, "MENU_COMMAND")
    assert executer.MECHANISM_GAPS[LABEL] == stack_labeler.NOT_TRANSCRIBED["width"]
    assert executer.COMMANDS[LABEL][0] is executer.NeedsMechanism
    assert 'stacks16="Label...",ij.plugin.filter.StackLabeler' in \
        PROPS.read_text(encoding="utf-8")
    assert cs.mechanism_named(stack_labeler.NOT_TRANSCRIBED["width"]) == MECHANISM


def test_a_click_refuses_before_the_class_is_built():
    """`register_menu_rows` answers off `MECHANISM_GAPS`, so nothing constructs the class.

    That matters here more than it did for the three rows before it, because this class's own
    refusal is *swallowed* (§3): if a click did build it, the row would run its whole dialog,
    log an error and then stop two methods later. It does not get that far.
    """
    command, _arg = executer.COMMANDS[LABEL]
    with pytest.raises(shortfall.NotTranscribed) as exc:
        command().run(executer.MECHANISM_GAPS[LABEL])
    assert "getStringWidth" in str(exc.value)
    assert MECHANISM in str(exc.value)


def test_the_sentence_names_exactly_one_mechanism():
    """`tests/test_command_registry.py` requires the patterns to stay disjoint over every live
    refusal; this is the same question asked of this row's four sentences one at a time.

    Only `width` is a row. The other three are **sites**, and all three would match the same
    name — which is why `MENU_GAPS` carries one of them and the module docstring carries the
    rest.
    """
    import command_survey as cs

    resolved = {}
    for key, sentence in stack_labeler.NOT_TRANSCRIBED.items():
        resolved[key] = [name for name, pattern in cs.MECHANISM_NAMES
                         if re.search(pattern, sentence)]
    # The two rasteriser sites name it, and each names it exactly once.
    assert resolved["width"] == [MECHANISM]
    assert resolved["draw"] == [MECHANISM]
    # The other two name **nothing** this table declares, and that is the right answer rather
    # than an omission: `command_survey.py:1187-1192` rules `ij.gui.TextRoi` out as a name —
    # *"naming the class would price a module that deliberately transcribes one method of a
    # 743-line file"* — and neither site is a row, so neither needs a mechanism to wait on.
    assert resolved["overlay"] == []
    assert resolved["font"] == []


# ===========================================================================
# 3. The refusal is raised inside a listener, and ij1's own dialog swallows it
# ===========================================================================

def test_the_listener_refuses_and_show_dialog_returns_anyway():
    """**ij1's arrangement, transcribed, and it moves where the row visibly stops.**

    `GenericDialog.finalizeRecording:1581-1586` catches whatever a `DialogListener` throws,
    beeps and logs it — *"deliberately, because a modal dialog covering the input is worse
    than a logged error"*. So `dialog_item_changed` raises at `:158` and `show_dialog` returns
    its flags, with the refusal in `IJ.logs`. A driven click then reaches `drawLabel:201`,
    which is the same method and the same mechanism two statements later.
    """
    plugin, logged = drive("a", " format=0 starting=0 interval=1 x=5 y=20 font=18 "
                                "text=[] range=1-17 ")
    assert plugin.flags == 63
    assert any("getStringWidth" in line for line in logged)
    assert any("dialogItemChanged:158" in line for line in logged)
    # The seven statics above the raise were all written, which is what makes the `listener`
    # group gradable at all.
    assert (stack_labeler.x, stack_labeler.y, stack_labeler.font_size) == (5, 20, 18)
    assert plugin.font == ("SansSerif", 0, 18)
    # And the three below it were not.
    assert plugin.max_width == 0
    assert plugin.field_width == 0


def test_the_raise_is_the_same_sentence_from_both_statements():
    """`:158` and `:201` are one mechanism and one `_refuse`, so the two cannot drift."""
    imp = sv._image("a")
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    plugin.font = ("SansSerif", 0, 18)
    with pytest.raises(shortfall.NotTranscribed) as exc:
        plugin.draw_label(None, 1, 0)
    assert stack_labeler.NOT_TRANSCRIBED["width"] in str(exc.value)
    # `drawLabel:199` runs first, so the string the row was about to draw is in the message.
    assert "'0 '" in str(exc.value)


def test_the_invalid_number_veto_is_above_the_refusal():
    """`:149` is the one path a click takes *past* `:158` without refusing there.

    `gd.invalidNumber()` is set by `getNextNumber` and by nothing else, so only the three
    numeric fields can trip it — `Starting value:` and `Interval:` are string fields whose
    `Tools.parseDouble` answers NaN in silence. The reference's `opt=17` case proves the
    silence; this proves the veto.
    """
    plugin, logged = drive("a", " format=0 starting=0 interval=1 x=abc y=20 font=18 "
                                "text=[] range=1-17 ")
    # ij1 logs a *Macro Error* of its own here — `GenericDialog.getNextNumber:1221-1226`,
    # which is `generic_dialog`'s transcribed `IJ.error` and not this row's refusal. What
    # matters is that the refusal is not among them.
    assert not any("getStringWidth" in line for line in logged)
    assert any("Numeric value expected" in line for line in logged)
    assert plugin.font is None
    # And the NaN arm is not a veto: the reference recorded ij1 reaching `:164` for it.
    _plugin, logged2 = drive("a", " format=0 starting=abc interval=xyz x=5 y=20 font=18 "
                                  "text=[] range=1-17 ")
    assert any("getStringWidth" in line for line in logged2)


# ===========================================================================
# 4. The macro fork the table asked for a reading of
# ===========================================================================

def test_macro_fork_tsv_still_records_this_row_as_unread():
    """`docs/wayfinder/macro-fork.tsv:191` is the question §5 of the rows doc answers.

    Read out of the table rather than restated, so the day the fork instrument re-derives it
    this assertion moves with it instead of the prose going quietly stale.
    """
    with MACRO_FORK.open(encoding="utf-8", newline="") as fh:
        row = next(r for r in csv.DictReader(fh, delimiter="\t") if r["label"] == LABEL)
    assert "structural:macro-running@StackLabeler.showDialog:59" in row["sites"]
    assert "macro-running=unread" in row["reference_arm"]
    assert "macro-running=unread" in row["click_arm"]


def test_the_fork_is_macro_running_and_not_the_options_string():
    """**`Macro.setOptions` does not set `IJ.macroRunning`**, which is what makes the fork
    reachable at all — and `IJ.macro_running` is a *method* here.

    `if not IJ.macro_running:` would be a bound method, always truthy, and `_macro_reset` would
    run on every click. The reference caught that as five disagreeing `macroarm` cells; this
    is the property that would catch it again.
    """
    assert callable(IJ.macro_running)
    macro.set_options(" interval=0 ")
    assert macro.get_options() is not None
    assert IJ.macro_running() is False
    assert "return macroRunning;" in java(IJ_JAVA, 434, 436)


def test_the_two_arms_part_on_the_options_string_they_do_not_name(reference):
    """The reading: with a string that names every key the arms are **identical**.

    They part only where the reset writes something the listener does not overwrite. The count
    is derived from the reference rather than asserted as a number in prose.
    """
    arms: dict[tuple[str, str], dict[str, str]] = {}
    for row in reference:
        if row["group"] != "macroarm":
            continue
        running, opt = (p.split("=")[1] for p in row["state"].split("|"))
        arms.setdefault((opt, running), {})[row["field"]] = row["value"]
    opts = sorted({opt for opt, _ in arms})
    differing = {opt: sorted(f for f in arms[(opt, "true")]
                             if arms[(opt, "true")][f] != arms[(opt, "false")][f])
                 for opt in opts}
    # `opt=0` names format, starting, interval, x, y, font, text and range — every key the
    # reset touches — and the two arms agree on all fifteen fields.
    assert differing["0"] == ["macroRunning"]
    # ` slice=3 interval=1 ` is the sharpest: the reset rewrites the options themselves, so
    # `range=` exists on one arm and not the other and `firstFrame` follows it.
    assert set(differing["3"]) >= {"firstFrame", "options.after", "format", "start", "text"}
    assert arms[("3", "true")]["options.after"] == "[ range=3 interval=1   ]"
    assert arms[("3", "false")]["options.after"] == "[ slice=3 interval=1  ]"
    assert arms[("3", "true")]["firstFrame"] == "3"
    assert arms[("3", "false")]["firstFrame"] == "1"


def test_interval_zero_selects_text_only_when_no_format_is_named():
    """`:69-70`, both arms of its second conjunct."""
    _plugin, _logged = drive("a", " interval=0 starting=0 ", running=True)
    assert stack_labeler.label_format() == stack_labeler.TEXT
    stack_labeler.reset()
    _plugin2, _logged2 = drive("a", " format=[00:00] interval=0 ", running=True)
    assert stack_labeler.label_format() == stack_labeler.MIN_SEC


# ===========================================================================
# 5. The selection seeds three statics off a clipped rectangle
# ===========================================================================

def test_the_seed_reads_the_clip_rectangle_and_not_the_selection():
    """`showDialog:50-58`, and the clip is the half a reader would miss.

    `ip.getRoi()` is `ImageProcessor.setRoi(int,int,int,int)`'s answer (`:855-880`), which
    **intersects** with the image; a selection two pixels down and ninety tall on a 64-pixel
    image gives a 62-pixel rectangle. The font size moves by a whole clamp on it.
    """
    imp = sv._image("a")
    imp.roi = Roi(1, 2, 20, 90)
    assert imp.roi.bounds_rect() == (1, 2, 20, 90)
    assert stack_labeler._processor_roi(imp) == (1, 2, 20, 62)
    stack_labeler._seed_from_roi(stack_labeler._processor_roi(imp), imp)
    assert (stack_labeler.x, stack_labeler.y) == (1, 64)
    assert stack_labeler.font_size == 65
    # Off the unclipped bounds it would have been the 80 ceiling instead.
    stack_labeler.reset()
    stack_labeler._seed_from_roi((1, 2, 20, 90), imp)
    assert stack_labeler.font_size == 80


def test_a_selection_the_size_of_the_image_seeds_nothing():
    """`:52`'s guard is *strictly smaller in either axis*, so a full-size selection and no
    selection at all take the same arm."""
    imp = sv._image("a")
    for rect in ((0, 0, 64, 64), (0, 0, imp.width, imp.height)):
        stack_labeler.reset()
        stack_labeler._seed_from_roi(rect, imp)
        assert (stack_labeler.x, stack_labeler.y, stack_labeler.font_size) == (5, 20, 18)


def test_the_two_font_constants_are_ij1s_and_are_named():
    """`1.10526` and `0.934211` appear nowhere else in `StackLabeler.java` and nowhere in ij1
    with a comment. Named as module constants so a reader can tell a transcription from an
    invention."""
    source = SL_JAVA.read_text(encoding="utf-8")
    assert source.count("1.10526") == 1
    assert source.count("0.934211") == 1
    assert "(int) ((roi.height - 1.10526)/0.934211)" in java(SL_JAVA, 55, 55)
    assert stack_labeler.ROI_FONT_OFFSET == 1.10526
    assert stack_labeler.ROI_FONT_SCALE == 0.934211


# ===========================================================================
# 6. getStringWidth is not a sum of advances, and the count says so
# ===========================================================================

def test_the_glyph_term_wins_on_ten_of_the_widths_the_reference_measured(reference):
    """**The refusal, as a count rather than as a reading.**

    `ImageProcessor.getStringWidth` is `max(FontMetrics.getStringBounds, GlyphVector
    pixel bounds)`. If the first term always won, `fonts.java_string_bounds_width` would be
    the whole of what this row needs and the refusal would be at `drawString` instead. It does
    not: on 10 of the 208 measured cases the second term wins, and every one of them is an
    8-bit or RGB processor at 18 px or more.
    """
    cases: dict[str, dict[str, str]] = {}
    for row in reference:
        if row["group"] == "width":
            cases.setdefault(row["state"], {})[row["field"]] = row["value"]
    assert len(cases) == 208
    winners = [state for state, fields in cases.items() if fields["winner"] == "pixel"]
    assert len(winners) == 10
    for state in winners:
        kind, size, _s = (p.split("=", 1)[1] for p in state.split("|"))
        assert kind in ("byte", "color"), state
        assert int(size) >= 18, state
    # And the split is the antialiasing flag, not the processor as such: every case where the
    # glyph term wins has it on, and `setupFontMetrics:1406-1407` is what clears it.
    assert all(cases[state]["antialiased"] == "true" for state in winners)
    assert "antialiased text not supported on 16 and 32 bit images" in java(IP_JAVA, 1406, 1407)


def test_the_advance_table_would_have_been_right_on_the_other_182(reference):
    """The honest half: `metricBounds` **is** the advance sum, and it is the answer 198 times.

    So a transcription built on `src/pyfiji/ij1/font_advances.txt` would have been green on
    every cell but ten — and the ten are `0`, `00:00`, `00:00:00` and `Text` at the default
    18 px on an 8-bit image, which is what the default click produces. That is the difference
    between a gap a reference can see and one it cannot, and it is `hyper_stack_maker.
    label_hyperstack`'s argument arriving from the other direction.
    """
    metric_wins = sum(1 for r in reference
                      if r["group"] == "width" and r["field"] == "winner"
                      and r["value"] == "metric")
    assert metric_wins == 198
    strings = {r["state"].split("s=[")[1][:-1] for r in reference
               if r["group"] == "width" and r["field"] == "winner"
               and r["value"] == "pixel"}
    assert strings == {"0", "00:00", "00:00:00", "Text"}


def test_the_two_adr_0014_specimens_are_one_processor_type_each():
    """`command-effects.tsv:191` drove an 8-bit and a 16-bit stack, which is one of each side
    of the antialiasing split — and both moved pixels, so both reached `drawString`."""
    row = effects_row()
    assert row["klass"] == "ij.plugin.filter.StackLabeler"
    assert "8bit" in row["pre_a"] and "16bit" in row["pre_b"]
    assert "img.px=d3ad2131>0f0eac2f" in row["obs_a"]
    assert "img.px=95e1f19c>afe59c8e" in row["obs_b"]
    assert "+.label.format=0" in row["obs_a"] and "+.label.format=0" in row["obs_b"]


# ===========================================================================
# 7. The width is measured against a label the row never draws
# ===========================================================================

def test_the_measured_string_is_one_interval_past_the_last_one_drawn(reference):
    """`:158` calls `getString(defaultLastFrame, ...)`; `drawLabel` is called with
    `image-1`, so the widest label a click draws is `getString(stackSize-1, ...)`.

    At 17 slices both spell two digits and the overshoot is invisible. At ten they are `10 `
    and `9 `, and the reference measures those at 25 and 15 px — so every label on a
    ten-slice stack is right-aligned against a column 10 px wider than the widest of them.
    """
    imp = sv._image("ten")
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    assert plugin.default_last_frame == 10
    measured = plugin.get_string(plugin.default_last_frame, 1.0, stack_labeler.NUMBER)
    widest_drawn = plugin.get_string(imp.stack_size() - 1, 1.0, stack_labeler.NUMBER)
    assert (measured, widest_drawn) == ("10 ", "9 ")
    widths = {r["state"].split("s=[")[1][:-1]: r["value"] for r in reference
              if r["group"] == "width" and r["field"] == "getStringWidth"
              and r["state"].startswith("kind=byte|size=18|")}
    assert (widths["10 "], widths["9 "]) == ("25", "15")


def test_field_width_is_zero_on_the_call_that_measures_and_it_does_not_show():
    """`zeroFill` reads `fieldWidth`, which `:159-163` assigns **three statements below** the
    `:158` that calls `getString`. So the measured spelling is unpadded — and it makes no
    difference, because `zeroFill` only inserts digits and every digit advances the same.

    Written down as a measured negative rather than reported as a bug: a face with
    proportional digits would make it visible immediately.
    """
    plugin = stack_labeler.StackLabeler()
    assert plugin.field_width == 0
    assert plugin.zero_fill(7) == "7"
    plugin.field_width = 4
    assert plugin.zero_fill(7) == "0007"
    assert java(SL_JAVA, 158, 158).strip().startswith("maxWidth = ip.getStringWidth")
    assert "fieldWidth = 1;" in java(SL_JAVA, 159, 159)


# ===========================================================================
# 8. The six formats
# ===========================================================================

@pytest.mark.parametrize("fmt,index,interval,want", [
    (stack_labeler.NUMBER, 0, 1.0, "0 "),
    (stack_labeler.NUMBER, 16, 1.0, "16 "),
    (stack_labeler.ZERO_PADDED_NUMBER, 0, 1.0, " 00"),
    (stack_labeler.MIN_SEC, 1, 90.0, "01:30 "),
    (stack_labeler.MIN_SEC, 999, 90.0, "58:30 "),
    (stack_labeler.HOUR_MIN_SEC, 999, 90.0, "24:58:30 "),
    (stack_labeler.TEXT, 5, 1.0, ""),
])
def test_the_formats_spell_what_the_reference_measured(fmt, index, interval, want):
    imp = sv._image("a")
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    plugin.field_width = 2
    assert plugin.get_string(index, interval, fmt) == want


def test_an_hourly_interval_labels_every_frame_the_same_in_min_sec():
    """`pad((int)Math.floor((itime/60)%60))` wraps the minutes at 60 and drops the hours.

    At a 3,600-second interval every frame reads `00:00 ` — the same six characters on all
    seventeen slices. `HOUR_MIN_SEC` one line down has the hour and does not.
    """
    imp = sv._image("a")
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    assert {plugin.get_string(i, 3600.0, stack_labeler.MIN_SEC)
            for i in range(17)} == {"00:00 "}
    assert plugin.get_string(2, 3600.0, stack_labeler.HOUR_MIN_SEC) == "02:00:00 "


def test_the_number_and_padded_formats_put_the_text_on_opposite_sides():
    """`:261` is `IJ.d2s(...)+" "+text` and `:267` is `text+" "+str`, so an empty text gives a
    trailing space on one and a leading one on the other."""
    imp = sv._image("a")
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    assert plugin.get_string(3, 1.0, stack_labeler.NUMBER) == "3 "
    assert plugin.get_string(3, 1.0, stack_labeler.ZERO_PADDED_NUMBER) == " 3"
    assert 'str=IJ.d2s(time, decimalPlaces)+" "+text' in java(SL_JAVA, 261, 261)
    assert 'str = text +" " + str' in java(SL_JAVA, 267, 267)


def test_zero_padding_turns_itself_off_at_a_fractional_interval():
    """`:263-266` — with `decimalPlaces` non-zero the arm is `IJ.d2s` and `zeroFill` is not
    called at all, so ticking *0000* and typing `0.25` silently stops padding."""
    imp = sv._image("a")
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    plugin.field_width = 4
    assert plugin.get_string(2, 1.0, stack_labeler.ZERO_PADDED_NUMBER) == " 0002"
    stack_labeler.decimal_places = 2
    assert plugin.get_string(2, 0.25, stack_labeler.ZERO_PADDED_NUMBER) == " 0.50"


def test_pad_widens_to_two_characters_and_only_two():
    plugin = stack_labeler.StackLabeler()
    assert [plugin.pad(n) for n in (-5, 0, 1, 9, 59, 100)] == \
        ["-5", "00", "01", "09", "59", "100"]


def test_the_label_format_strips_an_extension_unless_it_ends_in_a_digit():
    """`ImageStack.getShortSliceLabel:281-293`, and `:289`'s `!Character.isDigit` is the
    clause worth measuring: `plane1.tif` becomes `plane1` and `x.tif4` does not become `x`."""
    import numpy as np

    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    for label, want in (("plane1.tif", "plane1"), ("x.tif4", "x.tif4"),
                        ("two words.tif", "two words"), ("a\nb", "a"), (None, None)):
        imp = ImagePlus("l", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8), GRAY8)
        stack = image_stack.stack_of(imp)
        stack.set_slice_label(label, 1)
        assert stack.get_short_slice_label(1) == want
    assert "!Character.isDigit(shortLabel.charAt(len-1))" in java(STACK_JAVA, 289, 289)


def test_an_index_past_the_stack_is_void_and_an_absent_label_is_not():
    """`:281-285` — two failures, two different strings, and the second one is one-based."""
    import numpy as np

    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    imp = ImagePlus("l", np.zeros((1, 1, 1, 8, 8), dtype=np.uint8), GRAY8)
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    assert plugin.get_string(0, 1.0, stack_labeler.LABEL) == "null slice label (1)"
    assert plugin.get_string(1, 1.0, stack_labeler.LABEL) == "void"


# ===========================================================================
# 9. getRange's four repairs
# ===========================================================================

@pytest.mark.parametrize("typed,want", [
    ("1-17", (1.0, 17.0)),
    ("3-9", (3.0, 9.0)),
    ("0-99", (1.0, 17.0)),
    ("9-3", (1.0, 17.0)),
    ("5", (5.0, 17.0)),
    ("abc", (1.0, 17.0)),
    ("1 - 17", (1.0, 17.0)),
    ("-4", (4.0, 17.0)),
    ("2-5-9", (2.0, 17.0)),
    ("2.7-8.9", (2.0, 8.0)),
])
def test_the_range_field_repairs_what_the_reference_measured(typed, want):
    """The hyphen is a **delimiter**, so `-4` is the single token `4` and a negative bound is
    not expressible; an inverted pair is discarded rather than swapped."""
    macro.set_options(None)
    gd = generic_dialog.GenericDialog("Label Stacks")
    gd.add_string_field("Range:", typed)
    gd.reset_counters()
    assert stack_labeler.StackLabeler().get_range(gd, 1, 17) == want


def test_an_empty_range_field_throws_the_way_ij1_does():
    """`Tools.split` answers a zero-length array and `:116` indexes `range[0]`. The field is
    free text, so this is reachable — and the reference recorded it as its one `RAISED`."""
    macro.set_options(None)
    gd = generic_dialog.GenericDialog("Label Stacks")
    gd.add_string_field("Range:", "")
    gd.reset_counters()
    with pytest.raises(IndexError):
        stack_labeler.StackLabeler().get_range(gd, 1, 17)


# ===========================================================================
# 10. setup, updateIndex, and the preference
# ===========================================================================

def test_a_virtual_stack_withholds_does_stacks_and_forces_the_overlay():
    """`:40` and `:42`, the one branch nothing in `src/pyfiji` can reach on its own.

    `image_stack.Stack.is_virtual` is ij1's base-class `false`, so the survey's
    `_make_virtual` is the double — `tools/pfr_reference.js`' argument, narrowed to one
    predicate.
    """
    plain = stack_labeler.StackLabeler()
    plain.setup("", sv._image("a"))
    assert plain.flags == 63 and stack_labeler.use_overlay is False
    stack_labeler.reset()
    virtual = stack_labeler.StackLabeler()
    virtual.setup("", sv._image("virt"))
    assert virtual.flags == 31
    assert stack_labeler.use_overlay is True


def test_update_index_is_a_rescale_and_agrees_with_the_frame_anyway(reference):
    """`:189-196` multiplies the flat index by frames-over-planes and truncates, so six
    consecutive planes of a 2/3/4 hyperstack share one label.

    The worry is that it drifts from `convertIndexToPosition`'s frame, which
    `drawLabel:214-218` reads two statements later off the same image. **It does not**, and
    the reference is what says so rather than the arithmetic: 24 of 24 hyperstack cases.
    """
    imp = sv._image("hyper")
    plugin = stack_labeler.StackLabeler()
    plugin.setup("", imp)
    assert [plugin.update_index(n) for n in range(12)] == \
        [0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1]
    # `getStackIndex` walks channel fastest, so frame 2 begins at the seventh plane and
    # `updateIndex(6)` is the first index the rescale calls label 1 — the boundaries coincide.
    assert imp.position_from_index(6) == (2, 3, 1) and plugin.update_index(5) == 0
    assert imp.position_from_index(7) == (1, 1, 2) and plugin.update_index(6) == 1
    cases: dict[tuple[str, str], dict[str, str]] = {}
    for row in reference:
        if row["group"] == "index":
            cases.setdefault((row["specimen"], row["state"]), {})[row["field"]] = row["value"]
    hyper = [f for (spec, _s), f in cases.items()
             if f["isHyperStack"] == "true" and spec == "hyper"]
    assert len(hyper) == 24
    assert all(int(f["updateIndex"]) + 1 == int(f["position"].split(",")[2])
               for f in hyper)


def test_a_one_by_five_by_one_stack_is_not_a_hyperstack(reference):
    """`getNDimensions()>3` counts only axes above 1 (`ImagePlus.java:1296-1297`), so the
    `hyperz` specimen — 1 channel, 5 slices, 1 frame — is a plain stack.

    That makes `run:171` skip `updateIndex` for it and `showDialog:82-83`'s `getNSlices()`
    arm unreachable through a click. The same reading `z_axis_profiler.z_axis_profile_shape`
    records one class over, and the reference carries it as a cell.
    """
    imp = sv._image("hyperz")
    assert (imp.n_channels, imp.n_slices, imp.n_frames) == (1, 5, 1)
    assert imp.is_hyperstack() is False
    setup_cells = {r["field"]: r["value"] for r in reference
                   if r["group"] == "setup" and r["specimen"] == "hyperz"}
    assert setup_cells["isHyperStack"] == "false"
    assert setup_cells["defaultLastFrame"] == "5"


def test_the_preference_key_is_dotted_and_holds_a_double():
    """`Prefs.get(String,double)` is the accessor, so the key lives under its leading dot and
    the value is a `double` that `:14` casts. A file holding `2.9` selects `00:00`."""
    assert prefs.LABEL_FORMAT.name == ".label.format"
    assert prefs.LABEL_FORMAT.dotted
    assert prefs.LABEL_FORMAT.default == 0.0
    assert stack_labeler.label_format() == stack_labeler.NUMBER
    prefs.set(prefs.LABEL_FORMAT, 2.9)
    stack_labeler.reset()
    assert stack_labeler.label_format() == stack_labeler.MIN_SEC
    prefs.set(prefs.LABEL_FORMAT, 0.0)


def test_the_format_choice_is_matched_on_item_text_and_not_on_an_index():
    """`formats[0]` is the single character `0`, which is why `format=0` reads as `NUMBER` and
    looks like an index. The other five are words."""
    assert stack_labeler.FORMATS == ("0", "0000", "00:00", "00:00:00", "Text", "Label")
    assert 'formats = {"0", "0000", "00:00", "00:00:00", "Text","Label"}' in \
        java(SL_JAVA, 12, 12)
    _plugin, _logged = drive("a", " format=Label starting=0 interval=1 x=5 y=20 font=18 "
                                  "text=[] range=1-17 ")
    assert stack_labeler.label_format() == stack_labeler.LABEL
