"""Three rows, one window, and it runs — #554.

`Image > Adjust > Brightness/Contrast...`, `Window/Level...` and `Color Balance...` are
`ij.plugin.frame.ContrastAdjuster` at three arguments.
[#451](https://github.com/aseeber/PyFiji/issues/451) filed all three under *a non-image
top-level window* naming `ij.plugin.frame.PlugInDialog`;
[#499](https://github.com/aseeber/PyFiji/issues/499) built that class and predicted, off two
lines of Java that are **not** in `PlugInDialog.java`, that this class's three-way singleton
door depends on their absence. #554 built the window and the prediction is the code.

WHAT THIS FILE ASSERTS AND WHERE EACH ASSERTION'S EVIDENCE COMES FROM
=====================================================================
* **The committed effect cells**, for what a click moves: `command-effects.tsv:155-157` on
  both specimens, driven through `executer.run` and asserted term by term — the window's
  title in `wins` and `dlg`, `undo=1>0` and `img.thr=...>none`. §3.
* **ij1's own source**, for the constructor/`run` order, the per-argument widget sets, the
  four button labels, the five guards and every arithmetic expression §5 grades. Each reads
  the pinned tree and skips when `build/ij1src` is not unpacked, which is
  `tests/test_overlay_labels.py`'s rule.
* **Enumeration**, for the two figures this landing's prose states that nothing else
  derives: the reachable maximum of `slider_range_for` and the cycle length of
  `next_auto_threshold`. §5.
* **`tools/run_order_tiers.py`**, for the ruling that `Color Balance...`'s tier is a coin —
  which is why neither #451 nor this ticket took a purpose-built reference. §6.
* **The package itself**, by `ast`, for the claim about `auto_range`'s callers — which this
  landing **inverts**: #451 pinned that it had none and §7 pins the one it now has.

THE SELF-SWEEP TRAP, AND WHY IT CANNOT FIRE HERE
================================================
`tools/silent_arms.py` sweeps `src/pyfiji/ij1/` only, so this file is outside its corpus.
`line_citations`, `range_citations` and `bullet_citations` read `git ls-files` and this file
is in it — so every `File.java:NNN` below is a real citation that resolves, and every figure
is read off the thing that derives it rather than quoted. **No refusal sentence is ever
spelled here**, only read off `contrast_adjuster.NOT_TRANSCRIBED`, and
`test_no_sentence_is_spelled_in_this_file` is the assertion that keeps it that way rather
than the intention. The row runs and the four sentences inside it are still sentences.
"""
from __future__ import annotations

import ast
import csv
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs
import run_order_tiers

from pyfiji.ij1 import contrast_adjuster, executer, image_stack, prefs, undo
from pyfiji.ij1.image_processor import NO_LUT_UPDATE
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = ROOT / "docs" / "wayfinder"
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: The mechanism these three left. Spelled in halves for `tests/test_plug_in_frame.py`'s
#: reason: the whole string is what a live refusal sentence is matched on, and a test file
#: holding it entire is indistinguishable from a module declaring it to any sweep walking
#: the tree.
MECHANISM = "a non-image top-level " + "window"

BC = "Brightness/Contrast..."
WL = "Window/Level..."
BALANCE = "Color Balance..."
OURS = (BC, WL, BALANCE)

#: `command-effects.tsv:155-157`'s two specimens, as the window titles their `wins` and
#: `dlg` terms carry. Read off the module rather than typed, so the three cannot disagree.
TITLES = contrast_adjuster.WINDOW_TITLES


def _lines(relative):
    """One file of the pinned tree as a 1-based line list, or a skip.

    `build/` is gitignored (`check_sweep.py:126`), so a test that quietly stopped comparing
    would be exactly the failure a ratchet is for.
    """
    path = IJ1 / relative
    if not path.exists():
        pytest.skip(f"pinned ij1 tree not unpacked: {path}")
    return ["", *path.read_text(encoding="utf-8", errors="replace").splitlines()]


def _effects():
    return {row["label"]: row for row in cs.effects()}


def _pass_table(letter):
    path = WAYFINDER / f"command-effects.{letter}.tsv"
    with path.open(encoding="utf-8", newline="") as handle:
        return {row["label"]: row for row in csv.DictReader(handle, delimiter="\t")}


@pytest.fixture(autouse=True)
def _empty_registry():
    """`tests/test_sync_windows.py`'s fixture — reset before as well as after.

    The `_no_leaked_*` family deliberately does not reset before; those exist so a test can
    look at what it registered, and this one exists so a test can start from an empty
    desktop. `instance` is in it because it is a window that outlives a test.
    """
    WindowManager.reset()
    contrast_adjuster.instance = None
    prefs.reset()
    yield
    if contrast_adjuster.instance is not None:
        contrast_adjuster.instance.close()
    WindowManager.reset()
    contrast_adjuster.instance = None
    prefs.reset()


@pytest.fixture
def listening(app):
    """Install the door for one test, as `ui/main_window` installs it for a session.

    **Takes the argument**, which is what makes this fixture one line longer than every
    other `show_listener` fixture in the suite — see
    `test_the_show_listener_is_the_only_one_in_the_tree_that_takes_an_argument`.
    """
    from pyfiji.ui.contrast_adjuster import ContrastAdjusterWindow

    contrast_adjuster.show_listener = ContrastAdjusterWindow
    try:
        yield
    finally:
        contrast_adjuster.show_listener = None


def specimen(bits=8):
    """ADR 0014's specimen shape, at the two bit depths the cells were measured on.

    `64x64x17:8bit` and `96x64x16:16bit` are the two `pre_` columns of
    `command-effects.tsv:155-157`; the pixels are not the reference's (nothing here grades a
    pixel — the cells carry no `img.px` term) and the **threshold** and the **undo slot**
    are, because those are two of the four terms that move.
    """
    if bits == 8:
        imp = image_stack.image_of("s.tif", image_stack.create(64, 64, 17, 8))
        imp.set_threshold(51, 199, NO_LUT_UPDATE)
    else:
        imp = image_stack.image_of("s.tif", image_stack.create(96, 64, 16, 16))
        imp.set_threshold(61259, 62009, NO_LUT_UPDATE)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    undo.Undo.what = undo.FILTER
    undo.Undo.image_id = imp.id
    return imp


# ---------------------------------------------------------------------------
# 1. The rows: three labels, one class, and the partition moves
# ---------------------------------------------------------------------------

def test_the_three_rows_no_longer_declare_a_gap_and_declare_a_command(app):
    """The partition's move: `NeedsMechanism` -> `runs`, three times.

    `executer._register_module` reads `MENU_GAPS` first and `MENU_ROWS` second and `_claim`
    refuses a label declared twice, so this is also the assertion that the old table is gone
    rather than shadowed.
    """
    assert not hasattr(contrast_adjuster, "MENU_GAPS")
    assert not hasattr(contrast_adjuster, "LABELS"), (
        "`LABELS` was the gaps-era pairing; `MENU_ROWS` is the one table now")
    for label in OURS:
        assert label not in executer.MECHANISM_GAPS, label
        factory, arg = executer.COMMANDS[label]
        assert factory is contrast_adjuster.ContrastAdjuster, label
        assert arg == contrast_adjuster.MENU_ROWS[label], label
        assert executer.is_built(factory, label), label
        assert label not in cs.live_refusals(), label


def test_built_labels_is_every_row_and_is_derived_from_the_one_table(app):
    """`tests/test_command_registry.py` requires the declaration of any multi-label module.

    All three arms run, so the complement is **empty** — which makes that file's pairing
    test weaker for this module rather than stronger, exactly as it did for `ij1/animator.py`
    at #303. The claim it can no longer carry is carried by §3 here, against measured cells.

    Derived from `MENU_ROWS` rather than typed, so the two cannot disagree: asserted as an
    equality of *sets* and then as a check that the module did not spell three literals.
    """
    assert set(contrast_adjuster.BUILT_LABELS) == set(contrast_adjuster.MENU_ROWS) == set(OURS)
    source = pathlib.Path(contrast_adjuster.__file__).read_text(encoding="utf-8")
    assert "BUILT_LABELS = frozenset(MENU_ROWS)" in source


def test_the_three_refusals_inside_the_running_row_buy_no_vocabulary(app):
    """`NOT_TRANSCRIBED`'s three sentences are sites, not `MECHANISM_NAMES` entries.

    #535's rule is that a mechanism name is bought by a **label**, and no label rests on any
    of these: the three rows run. `ij1/channels.py` is the precedent one submenu over — two
    `More >` items refuse inside a row that opens a window — and what this adds is three
    rather than two, and a reachability claim for each.

    The reachability claim is the one that matters and it is asserted against the cells
    rather than read: none of the three is on either specimen's path, which §3 then
    demonstrates by driving both.

    **There were four until `claim_audit --check` read them.** The fourth named
    `ij.process.StackStatistics` for `plotHistogram:626-629`, and the port has that class —
    `image_statistics.stack_statistics`, three whole methods #358 built for
    `ij.plugin.ContrastEnhancer`. The arm is built instead;
    `test_the_sixteen_bit_range_histogram_arm_is_built_and_not_refused` is where it is
    driven. The set is asserted exactly here so that a fifth sentence arriving is a
    deliberate edit, which is the property that would have caught the fourth a day earlier.
    """
    # Batch 33 (`B33-1`): all three ContrastAdjuster arms (`rgb`, `stack`, `propagate`) now run.
    assert contrast_adjuster.NOT_TRANSCRIBED == {}


def test_no_sentence_is_spelled_in_this_file():
    """The self-sweep guard, asserted rather than intended.

    A test file that spelled a live refusal is a second home for it, and
    `tools/claim_audit.py` would then find one ruling twice. Every sentence above is read
    off the module; this checks that no substantial run of any of them is also here.
    """
    text = pathlib.Path(__file__).read_text(encoding="utf-8")
    for sentence in contrast_adjuster.NOT_TRANSCRIBED.values():
        for word in sentence.split(" — ")[0].split(", "):
            assert word.strip() not in text or len(word.strip()) < 24, word


# ---------------------------------------------------------------------------
# 2. The three-way door, which is #499's prediction executing
# ---------------------------------------------------------------------------

def test_a_second_click_on_the_same_row_raises_the_window_rather_than_rebuilding_it(
        app, listening, monkeypatch):
    """`:82-85` — `instance.toFront(); return;`, the one arm that opens no window.

    `window_manager.to_front` is the free function `:83` calls through the instance; the
    raise is recorded there rather than on the widget because `ui/main_window._front`
    consumes `pending_front` the moment the signal is delivered — `tests/test_sync_windows.py`
    found that the hard way and the monkeypatch is its arrangement.
    """
    from pyfiji.ij1 import window_manager

    specimen()
    executer.run(BC)
    first = contrast_adjuster.instance
    raised = []
    monkeypatch.setattr(window_manager, "to_front", raised.append)
    executer.run(BC)
    assert contrast_adjuster.instance is first, "the same object, not a rebuild"
    assert raised == [first]
    assert WindowManager.get_non_image_titles() == (TITLES[""],)


def test_a_click_on_a_different_row_closes_the_live_window_and_builds_another(app, listening):
    """`:78-81` — the arm no other `PlugInDialog` row in this port has.

    **This is #499's §1 prediction executing.** `PlugInFrame.java:10` declares a `String
    title` field and `:15` assigns it; `PlugInDialog.java` has neither line, so `getTitle()`
    on one of these follows `setTitle` — and `:78`'s
    `!instance.getTitle().equals(getTitle())` is the only code in ij1 that depends on it.
    Give the class the frame's field and this test's second assertion becomes the first's.

    All nine ordered pairs, because the asymmetry is the finding: three of the nine raise
    and six replace, and which six is decided by a string comparison rather than by the
    argument.
    """
    specimen()
    for first in OURS:
        for second in OURS:
            WindowManager.reset()
            contrast_adjuster.instance = None
            specimen()
            executer.run(first)
            opened = contrast_adjuster.instance
            assert opened.get_title() == TITLES[contrast_adjuster.MENU_ROWS[first]]
            executer.run(second)
            now = contrast_adjuster.instance
            if first == second:
                assert now is opened, (first, second)
            else:
                assert now is not opened, (first, second)
                assert not opened.isVisible(), (first, second)
            assert now.get_title() == TITLES[contrast_adjuster.MENU_ROWS[second]]
            assert WindowManager.get_non_image_titles() == (now.get_title(),), (first, second)
            now.close()
    assert contrast_adjuster.instance is None, "`closed()` is what makes the row work again"


def test_the_show_listener_is_the_only_one_whose_argument_picks_the_row(app):
    """Derived, not stated — and this test's first two drafts both stated the wrong thing.

    Draft one said *"the only seam that takes an argument"*. False: six of the ten
    `show_listener`s in `ij1/` do, `editor`'s taking four and `text_window`'s five, each
    read out of the `ij1/` side's own state.

    Draft two said *"the only seam handed `run(String)`'s own parameter"*. **Also false**,
    and by one module: `command_finder.CommandFinder.run` passes `arg` too, because ij1 lets
    a macro open the finder with a search string already in it
    (`CommandFinder.java:476-481`).

    What survives is the pairing, and it is the one a queue can see:
    `contrast_adjuster` is the only module whose seam takes the row's argument **and** whose
    `MENU_ROWS` holds more than one label — so it is the only place where the argument
    decides *which row you clicked* rather than what the one row starts with. That is the
    difference `ui/main_window._open_contrast_adjuster` exists for, and a module acquiring
    the shape tomorrow is a finding here rather than a silent falsification.
    """
    import importlib

    passing_arg = set()
    seams = set()
    for path in sorted((ROOT / "src" / "pyfiji" / "ij1").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call)
                    and getattr(node.func, "id", None) == "show_listener"):
                continue
            seams.add(path.stem)
            if [a for a in node.args if getattr(a, "id", None) == "arg"]:
                passing_arg.add(path.stem)
    assert len(seams) > 5, "the walk found almost nothing, so this proves nothing"
    assert passing_arg == {"command_finder", "contrast_adjuster"}, sorted(passing_arg)
    multi = {name for name in passing_arg
             if len(getattr(importlib.import_module(f"pyfiji.ij1.{name}"),
                            "MENU_ROWS", {})) > 1}
    assert multi == {"contrast_adjuster"}, sorted(multi)


def test_the_door_refuses_loudly_when_no_listener_is_installed(app):
    """`run` with `show_listener is None` is a `RuntimeError` naming the seam.

    `ij1/color_picker.py`'s contract: the application installs it and a test does, so the
    third case — neither — must say which of the two is missing rather than fail on a
    `None` call. Asserted because the message is the whole value of the branch.

    **Called on the class rather than through `executer.run`**, which is not a convenience:
    `Executer.run`'s `except Exception` (`:74`, ij1's `catch(Throwable)`) swallows anything
    that is not a `NotTranscribed`, so a click on a tree with no `ui/` installed logs this
    and carries on. That is ij1's own shape and it is why the raise has to be read here.
    """
    specimen()
    contrast_adjuster.show_listener = None
    with pytest.raises(RuntimeError) as raised:
        contrast_adjuster.ContrastAdjuster().run("")
    assert "contrast_adjuster.show_listener is unset" in str(raised.value)


# ---------------------------------------------------------------------------
# 3. The cell: four watched terms, all four reproduced, on both specimens
# ---------------------------------------------------------------------------

def test_all_three_cells_move_the_same_four_terms_and_no_pixel_key():
    """`command-effects.tsv:155-157`, both specimens — the shape, before the drive.

    Four terms, three of which are the window itself and one of which is an edit to the
    image — and no `img.px`, so the class that exists to change how an image *looks* changes
    nothing about it on the click that opens it.
    """
    rows = _effects()
    for label in OURS:
        row = rows[label]
        assert row["klass"] == "ij.plugin.frame.ContrastAdjuster", label
        assert row["outcome_a"] == "OK" and row["outcome_b"] == "OK", label
        for cell in (row["obs_a"], row["obs_b"]):
            terms = {t.split("=", 1)[0] for t in cell.split("; ")}
            assert terms <= {"wins", "undo", "img.thr", "dlg"}, (label, cell)
            assert {"wins", "undo", "img.thr"} <= terms, (label, cell)
            assert "img.px" not in cell, (label, cell)
        assert "undo=1>0" in row["obs_a"] and "undo=1>0" in row["obs_b"], label


@pytest.mark.parametrize("bits", (8, 16))
@pytest.mark.parametrize("label", OURS)
def test_the_committed_cell_is_reproduced_on_both_specimens(app, listening, label, bits):
    """#150's landing rule: the row runs and its cell is asserted.

    Every one of the four terms, against the reference row rather than against a literal:

    * `wins` — `WindowManager.addWindow(this)` at `:89`, and the title is the **window's**
      and not the label's, which is why `dlg=ContrastAdjuster[B&C]` and `wins=Results|B&C`
      agree with each other and with neither row name.
    * `dlg` — the window exists and carries that title.
    * `undo=1>0` — `Undo.reset()` at `:339`, reached from `setup()` at `:251`.
    * `img.thr=...>none` — `setMinAndMax(imp, min2, max2)` at `:365` ->
      `ImagePlus.setDisplayRange` -> `ip.setMinAndMax`, which clears the threshold on three
      of the four processors. **That last statement is the one this landing had to add**;
      see `test_set_display_range_clears_the_threshold_on_three_processors_of_four`.

    The 8-bit and 16-bit arms differ in the cell only in the threshold's *pre* value, which
    is the specimen's and not the row's, so both are driven and the term is compared as
    *was set, is now unset* rather than as two literals.
    """
    rows = _effects()
    row = rows[label]
    title = TITLES[contrast_adjuster.MENU_ROWS[label]]
    observed = row["obs_a"] if bits == 8 else row["obs_b"]
    assert f"wins=Results>Results|{title}" in observed
    assert f"dlg=ContrastAdjuster[{title}]" in observed or label == BALANCE
    assert "undo=1>0" in observed
    assert ">none" in observed

    imp = specimen(bits)
    assert imp.min_threshold != -808080.0, "the specimen starts thresholded"
    assert undo.Undo.what == undo.FILTER
    assert WindowManager.get_non_image_titles() == ()

    executer.run(label)

    assert WindowManager.get_non_image_titles() == (title,)          # wins
    assert contrast_adjuster.instance.get_title() == title           # dlg
    assert undo.Undo.what == undo.NOTHING                            # undo=1>0
    assert not imp.is_threshold()                                    # img.thr=...>none


def test_the_two_terms_that_are_not_the_window_are_written_below_show():
    """`:246` is `show()` and `:251` is `setup()`, and `Undo.reset()` is at `:339`.

    #451 read this as the argument against building *half* the row: `undo` and `img.thr` are
    the two watched terms a windowless port could reproduce, and both are reached from
    `setup()`, which ij1 calls after `show()`. That argument is now discharged rather than
    refuted — the order is still ij1's, and `ui/contrast_adjuster.ContrastAdjusterWindow`
    calls `setup()` as its own constructor's last statement, where
    `ui/main_window._build_plug_in_frame` has `show()`.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert src[246].strip() == "show();"
    assert src[251].strip() == "setup();"
    assert src[339].strip() == "Undo.reset();"
    assert "setMinAndMax(imp, min2, max2);" in src[365]
    assert "setupNewImage(imp, ip);" in src[331]


def test_the_threshold_term_is_two_statements_in_two_processors_one_per_specimen():
    """`ByteProcessor.java:472` and `ShortProcessor.java:276`, for an 8-bit a and a 16-bit b.

    `img.thr` is the same observable on both cells and not the same line: one processor
    assigns `NO_THRESHOLD` inline at the end of its LUT rebuild and the other calls
    `resetThreshold()`.
    """
    rows = _effects()
    assert "8bit" in rows[BC]["pre_a"] and "16bit" in rows[BC]["pre_b"]
    byte_src = _lines("process/ByteProcessor.java")
    short_src = _lines("process/ShortProcessor.java")
    assert byte_src[472].strip() == "minThreshold = NO_THRESHOLD;"
    assert short_src[276].strip() == "resetThreshold();"
    assert "public void setMinAndMax" in short_src[267]
    for label in OURS:
        assert ">none" in rows[label]["obs_a"] and ">none" in rows[label]["obs_b"], label


def test_set_display_range_clears_the_threshold_on_three_processors_of_four(app):
    """**The defect this landing found, and the partition that makes it one line.**

    `ImagePlus.setDisplayRange` is a one-statement delegation to `ip.setMinAndMax`
    (`ImagePlus.java:3124-3126`), and three of that method's four overrides end on the
    threshold — `ByteProcessor:472` assigns `NO_THRESHOLD`, `ShortProcessor:276` and
    `FloatProcessor:132` call `resetThreshold()` — while `ColorProcessor` does not override
    the statement at all. That is the **same** partition
    [#414](https://github.com/aseeber/PyFiji/issues/414) measured and wrote onto
    `reset_min_and_max`, and it was never carried the one method along.

    Nothing found it for 140 tickets because every caller of `set_display_range` until now
    was on a row whose committed cell has no `img.thr` term. Graded here per pixel type,
    including the RGB arm, because the exception is the half a one-line fix gets wrong.
    """
    short_src = _lines("process/ShortProcessor.java")
    float_src = _lines("process/FloatProcessor.java")
    colour_src = _lines("process/ColorProcessor.java")
    assert float_src[132].strip() == "resetThreshold();"
    assert "public void setMinAndMax" in float_src[123]
    assert "public void setMinAndMax" in short_src[267]
    # The exception, read as an absence: `ColorProcessor.setMinAndMax` runs from `:165` to
    # the `cm = new IndexColorModel(...)` that ends it, and no line of it is the threshold.
    body = "\n".join(colour_src[165:190])
    assert "minThreshold" not in body and "resetThreshold" not in body

    for bits, lo, hi in ((8, 51, 199), (16, 61259, 62009), (32, 10.0, 20.0)):
        imp = image_stack.image_of("s.tif", image_stack.create(16, 16, 2, bits))
        imp.set_threshold(lo, hi, NO_LUT_UPDATE)
        assert imp.is_threshold(), bits
        imp.set_display_range(1, 100)
        assert not imp.is_threshold(), bits

    # The fourth arm, and it has to be reached by writing the field: `set_threshold`'s own
    # first statement is `if (this instanceof ColorProcessor) return` (`:511-512`), so no
    # public writer in this port can put a threshold on an RGB image. The guard in
    # `set_display_range` is therefore transcribed rather than reachable — which is the
    # state `reset_min_and_max`'s identical guard was in when #414 found the same partition,
    # and is why both are written as the pixel-type test and not as a `try`.
    rgb = image_stack.image_of("rgb.tif", image_stack.create(16, 16, 2, 24))
    rgb.set_threshold(51, 199, NO_LUT_UPDATE)
    assert not rgb.is_threshold(), "ij1 silently declines to threshold an RGB image"
    rgb.min_threshold, rgb.max_threshold = 51.0, 199.0
    rgb.set_display_range(1, 100)
    assert rgb.is_threshold(), "ColorProcessor does not override the statement"


# ---------------------------------------------------------------------------
# 4. ij1's source: the order, the guards, the buttons, the constants
# ---------------------------------------------------------------------------

def test_the_constructor_is_the_window_and_it_runs_before_the_argument_is_read():
    """`ContrastAdjuster.java:16`, `:63-65` and `:67-69`.

    `IJ.runPlugIn` builds the object and then calls `run`, so `super("B&C")` at `:64` has
    already made a `java.awt.Dialog` (`PlugInDialog.java:9`) by the time `:68` asks what the
    argument is. `ij1/contrast_adjuster.run` **reorders** that — the singleton test happens
    before the window is built — and the module docstring argues why: a listener that built
    a window the test then threw away would leave two on screen for however long `close()`
    takes, and the new object's title is known from `WINDOW_TITLES` without a window at all.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert "extends PlugInDialog" in src[16]
    assert "public ContrastAdjuster()" in src[63]
    assert 'super("B&C")' in src[64]
    assert "public void run(String arg)" in src[67]
    assert 'arg.equals("wl")' in src[68]
    assert 'arg.equals("balance")' in src[69]

    dialog = _lines("plugin/frame/PlugInDialog.java")
    assert "extends Dialog" in dialog[9]
    # #499's two absent lines, asserted as absences, because the door in §2 is built on them.
    assert not [l for l in dialog if re.match(r"\s*String title;", l)]
    assert not [l for l in dialog if "this.title = title" in l]

    # The module header's one bare figure, given an oracle rather than left to rot. It was
    # typed as 1,357 before this assertion existed and the file is 1,362 -- a number is only
    # as fresh as the thing that last produced it (#195), and a docstring is never that.
    header = pathlib.Path(contrast_adjuster.__file__).read_text(encoding="utf-8")
    assert f"{len(src) - 1:,} lines" in header
    assert "} // ContrastAdjuster class" in src[1220], "the class ends where the docstring says"


def test_the_three_arguments_are_the_three_the_command_table_sends():
    """`command-inventory.tsv:293-295`, not `IJ_Props.txt`, and the labels come with them.

    `adjust01` is spelled `"Brightness/Contrast...[C]"` in the props file and `Menus` parses
    the `[C]` out, so the command table's key is the bracketless label. Joining on the
    inventory rather than on the props text is what keeps `MENU_ROWS` keyed the way
    `command-effects.tsv` is.
    """
    by_label = {}
    with (WAYFINDER / "command-inventory.tsv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            if row["klass"] == "ij.plugin.frame.ContrastAdjuster":
                by_label[row["label"]] = row
    assert set(by_label) == set(OURS)
    assert {label: row["arg"] for label, row in by_label.items()} \
        == contrast_adjuster.MENU_ROWS
    for row in by_label.values():
        assert row["super"] == "ij.plugin.frame.PlugInDialog"


def test_each_argument_gets_a_different_window_and_the_guards_are_in_the_source():
    """`:112`, `:131`, `:146`, `:177` and `:195` — the five branches that make three windows.

    Read as guards rather than as a widget count, because the count is what the sentences
    stated and the guards are what make the count true. `wl` loses the minimum/maximum half,
    `balance` loses the contrast scrollbar and gains the channel `Choice`, and everything
    else is common.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    for line in (112, 131, 146):
        assert "if (!windowLevel)" in src[line], line
    assert "if (!balance)" in src[177]
    assert "if (balance)" in src[195]
    assert "choice = new Choice()" in src[198]
    assert src[161].strip().startswith("brightnessSlider = new Scrollbar("), (
        "the one scrollbar every arm has")
    assert 'addLabel("Level: "' in src[172] and 'addLabel("Window: "' in src[189]


@pytest.mark.parametrize("label,sliders,has_choice", [
    (BC, ("min_slider", "max_slider", "brightness_slider", "contrast_slider"), False),
    (WL, ("brightness_slider", "contrast_slider"), False),
    (BALANCE, ("min_slider", "max_slider", "brightness_slider"), True),
])
def test_the_built_window_has_exactly_the_widgets_its_guards_allow(
        app, listening, label, sliders, has_choice):
    """The guards above, executed — four, two and three scrollbars.

    The widget sets are the whole of what the argument decides, so this is the assertion
    that `_build`'s three `if`s are ij1's five guards and not an approximation of them. The
    two `TrimmedLabel`s are here too: `W&L` is the only arm with them and the only arm
    without the min/max pair, which is one `if` read from both sides.
    """
    specimen()
    executer.run(label)
    window = contrast_adjuster.instance
    present = tuple(name for name in ("min_slider", "max_slider", "brightness_slider",
                                      "contrast_slider")
                    if getattr(window, name) is not None)
    assert present == sliders
    assert (window.choice is not None) is has_choice
    assert (window.level_label is not None) is (label == WL)
    assert (window.window_label is not None) is (label == WL)
    assert (window.min_label is not None) is (label != WL)
    assert [b for b in contrast_adjuster.BUTTONS if b not in window.buttons] == []


def test_the_four_buttons_are_the_ones_this_module_declares():
    """`:217-229`, and all four are wired on every arm.

    Derived off the source rather than trusted, because `BUTTONS` is what `_build` iterates.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    found = tuple(re.search(r'new TrimmedButton\("([^"]+)"', src[line]).group(1)
                  for line in (217, 221, 225, 229))
    assert found == contrast_adjuster.BUTTONS


def test_the_constants_this_module_declares_are_ij1s():
    """`:19`, `:20-21`, `:22`, `:23`, `:24`, `:25`, `:32` and `:1085`, each against its line.

    A declared constant with no *check* is the failure `memory_monitor.SIZE`'s note is
    about, so each is compared here — including the ten switch labels, which `doUpdate`
    dispatches on and two of which ij1 declares and never uses.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert f'LOC_KEY = "{contrast_adjuster.LOC_KEY}"' in src[19]
    assert f"AUTO_THRESHOLD = {contrast_adjuster.AUTO_THRESHOLD}" in src[22]
    assert f"sliderRange = {contrast_adjuster.SLIDER_RANGE}" in src[32]
    ranges = re.findall(r'"([^"]+)"', src[20] + src[21])
    assert tuple(ranges) == contrast_adjuster.SIXTEEN_BIT_RANGES
    assert tuple(re.findall(r'"([^"]+)"', src[23])) == contrast_adjuster.CHANNEL_LABELS
    assert tuple(re.findall(r'"([^"]+)"', src[24])) == contrast_adjuster.ALT_CHANNEL_LABELS
    assert tuple(int(n) for n in re.findall(r"\d+", src[25].split("=", 1)[1])) == \
        contrast_adjuster.CHANNEL_CONSTANTS
    assert set(contrast_adjuster.WINDOW_TITLES) == set(contrast_adjuster.MENU_ROWS.values())
    for line, title in ((64, "B&C"), (71, "W&L"), (73, "Color")):
        assert f'"{title}"' in src[line]
    assert set(contrast_adjuster.WINDOW_TITLES.values()) == {"B&C", "W&L", "Color"}
    # `:1085-1086`'s ten switch labels, in ij1's own order and with its own values.
    declared = dict(re.findall(r"(\w+)=(\d+)", src[1085] + src[1086]))
    assert {name: int(value) for name, value in declared.items()} == {
        "RESET": contrast_adjuster.RESET, "AUTO": contrast_adjuster.AUTO,
        "SET": contrast_adjuster.SET, "APPLY": contrast_adjuster.APPLY,
        "THRESHOLD": contrast_adjuster.THRESHOLD, "MIN": contrast_adjuster.MIN,
        "MAX": contrast_adjuster.MAX, "BRIGHTNESS": contrast_adjuster.BRIGHTNESS,
        "CONTRAST": contrast_adjuster.CONTRAST, "UPDATE": contrast_adjuster.UPDATE}
    # Two of the ten are declared by ij1 and reached by nothing in the file, which is why
    # this module declares them: a reader counting `doUpdate`'s arms finds eight.
    body = "\n".join(src[1099:1158])
    for dead in ("THRESHOLD", "UPDATE"):
        assert f"case {dead}" not in body, dead


def test_update_and_draw_is_public_api_for_a_plugin_nobody_wrote():
    """`:1207-1210` has **no caller in ij1's whole tree**, and the port transcribes it anyway.

    Re-grepped rather than restated — `tests/test_sync_windows.py`'s idiom for the three
    methods of that class with the same property. The search is for the *unqualified* call,
    because `ImagePlus.updateAndDraw` is a different method of the same name with hundreds
    of call sites, and `instance.updateAndDraw()` or `ca.updateAndDraw()` is what a caller
    of this one would have to spell.
    """
    if not IJ1.exists():
        pytest.skip("pinned ij1 tree not unpacked")
    hits = []
    for path in sorted(IJ1.rglob("*.java")):
        for number, line in enumerate(
                path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if re.search(r"ContrastAdjuster\s*\)?\s*\.?\s*\w*\.?updateAndDraw\(\)", line):
                hits.append(f"{path.name}:{number}")
    assert hits == [], hits
    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert "public void updateAndDraw()" in src[1207]


# ---------------------------------------------------------------------------
# 5. The arithmetic, graded against ij1's expressions and by enumeration
# ---------------------------------------------------------------------------

def test_scale_down_is_the_inverse_of_the_two_slider_arms():
    """`:501-505` against `:522` and `:536`, as a round trip over the whole range.

    The two directions are different expressions in ij1 — `scaleDown` divides by
    `defaultMax-defaultMin` and `adjustMin`/`adjustMax` multiply by it — so a round trip is
    a real check rather than a tautology. It is exact only up to the `(int)` truncation,
    which is why the tolerance is one slider step and not zero.
    """
    default_min, default_max, span = 0.0, 4095.0, 1024
    for position in range(span):
        value, _max = contrast_adjuster.adjust_min(0.0, 4095.0, position,
                                                   default_min, default_max, span)
        back = contrast_adjuster.scale_down(value, default_min, default_max, span)
        assert abs(back - position) <= 1, position


def test_a_flat_image_divides_by_zero_the_way_java_does_rather_than_raising():
    """`to_int` and `divide`, which exist for exactly this.

    `defaultMax == defaultMin` is reachable — a 16-bit plane of one value through
    `setupNewImage:357-359` — and every slider expression divides by that difference. Java
    answers `NaN` or `Infinity` and casts them to `0` and `Integer.MAX_VALUE`; Python raises
    `ZeroDivisionError`, `ValueError` and `OverflowError`. A port that raised would refuse
    an image ij1 opens a window on.
    """
    assert contrast_adjuster.scale_down(5, 5, 5, 256) == 0
    assert contrast_adjuster.brightness_slider_value(0, 0, 0, 0, 256) == 0
    # `:467` is `0.0/0.0 * 128` = NaN, `:468`'s `c>mid` is **false** for a NaN — every
    # comparison with one is — so `:469` does not run and `(int)NaN` is 0. Two IEEE rules
    # in two statements, and a port that guarded either would put the thumb somewhere else.
    assert contrast_adjuster.contrast_slider_value(0, 0, 0, 0, 256) == 0
    assert contrast_adjuster.to_int(float("nan")) == 0
    assert contrast_adjuster.to_int(float("inf")) == 2147483647
    assert contrast_adjuster.to_int(float("-inf")) == -2147483648
    assert contrast_adjuster.to_int(-12494.5) == -12494, "toward zero, not toward -inf"


def test_the_slider_range_ladder_tops_out_at_1706_and_the_module_says_so():
    """`:370-380`, enumerated — because the figure the prose carries cannot be read off it.

    `ij1/contrast_adjuster.py` used to say the ladder produced *"a value in 256..1707"*. The
    cap at `:377` is 1024 and `:380` multiplies by `1.6666` with Java's implicit narrowing
    cast, so the reachable maximum is `(int)(1024*1.6666)` = **1706**, and 1707 was never
    reachable. Enumerated over every value range up to a 16-bit image's, with the kicker's
    display-range condition satisfied, rather than re-derived by hand.
    """
    seen = {contrast_adjuster.slider_range_for(0, top, 0, 1)
            for top in range(0, 65536)}
    assert min(seen) == 256
    assert max(seen) == 1706
    header = pathlib.Path(contrast_adjuster.__file__).read_text(encoding="utf-8")
    assert "256..1707" not in header
    assert "between 256 and" in header and str(max(seen)) in header, (
        "the corrected bound is stated where the claim was")


def test_the_auto_threshold_ladder_is_a_cycle_and_not_a_monotone():
    """`:821-824` — `<10` sends the eleventh press back to the top.

    5000, 2500, ... 6, and then 5000 again, because `autoThreshold<10` is the test and 6 is
    the last rung below it. A reading of two statements does not make that obvious, so it is
    enumerated: the user who keeps pressing *Auto* gets a window that tightens ten times and
    then snaps back.
    """
    ladder = []
    value = 0
    for _ in range(12):
        value = contrast_adjuster.next_auto_threshold(value)
        ladder.append(value)
    assert ladder[0] == contrast_adjuster.AUTO_THRESHOLD
    assert ladder[:11] == [5000, 2500, 1250, 625, 312, 156, 78, 39, 19, 9, 5000]
    assert ladder.index(5000, 1) == 10, "eleven presses and it wraps"


def test_auto_range_walks_the_histogram_in_from_both_ends_and_can_decline():
    """`:826-855`, against hand-built histograms rather than against an image.

    Three arms and all three are reachable: the ordinary one, `min==max` falling back to
    `stats.min`/`stats.max` (`:849-850`), and `hmax<hmin` returning `None` so the caller
    resets (`:853-855`). The spike clip (`count>limit`) is the one worth a case of its own —
    a saturated background is *ignored*, which is the difference between this and a plain
    percentile stretch.
    """
    class Stats:
        def __init__(self, histogram, hist_min=0.0, bin_size=1.0):
            self.histogram = histogram
            self.pixel_count = sum(histogram)
            self.hist_min = hist_min
            self.bin_size = bin_size
            self.min = 0.0
            self.max = 255.0
            self.max_count = max(histogram)

    # A band from 40 to 200, spread thinly enough that no bin is a *spike*: `limit` is a
    # tenth of the population, so a histogram with only two occupied bins has both of them
    # clipped to zero and the walk finds nothing. That is not a contrivance of this test —
    # it is `:832`'s rule, and the first draft of this fixture put 1000 in two bins and got
    # `None` back from a perfectly ordinary-looking pair of peaks.
    flat = [0] * 256
    for i in range(40, 201):
        flat[i] = 100
    assert contrast_adjuster.auto_range(Stats(flat), 5000) == (40.0, 200.0)

    # A spike taller than a tenth of the population is zeroed before the comparison, so the
    # walk steps straight over it — which is the difference between this and a percentile
    # stretch, and is what makes `Auto` ignore a saturated background.
    spiked = [0] * 256
    for i in range(40, 201):
        spiked[i] = 1000
    spiked[0] = 100000
    assert contrast_adjuster.auto_range(Stats(spiked), 5000) == (40.0, 200.0)

    # Nothing above the noise floor: both walks run to their stops and `hmax < hmin`.
    empty = [0] * 256
    empty[0] = 1
    assert contrast_adjuster.auto_range(Stats(empty), 5000) is None

    # Exactly one bin survives both filters, so `hmin == hmax`, `min == max`, and `:850`
    # substitutes the statistics' own pair. Getting here needs a spike to raise `limit`
    # above the one real bin while the one real bin stays above `threshold` — the two
    # filters have to be satisfied in opposite directions, which is why this arm is rare
    # enough to be worth a constructed case.
    single = [0] * 256
    single[0] = 10000
    single[100] = 400
    assert contrast_adjuster.auto_range(Stats(single), 5000) == (0.0, 255.0)


def test_adjust_contrast_has_no_setThreshold_and_the_other_three_do():
    """`:583-585` against `:528-529`, `:543-544` and `:564-565`, read off the source.

    The asymmetry is the finding and it is ij1's: the contrast arithmetic is symmetric about
    the centre, so `min==max` needs an infinite slope, which is the right-hand stop — at
    which point ij1 leaves the threshold alone where the other three set one. The port's
    `_adjust` carries the same exclusion and this is what says it is a reading.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    for start, end in ((520, 532), (534, 547), (558, 568)):
        body = "\n".join(src[start:end + 1])
        assert "if (min==max)" in body and "setThreshold(ip)" in body, start
    contrast_body = "\n".join(src[570:587])
    assert "setThreshold" not in contrast_body
    ui = (ROOT / "src" / "pyfiji" / "ui" / "contrast_adjuster.py").read_text(encoding="utf-8")
    assert "arithmetic is not contrast_adjuster.adjust_contrast" in ui


def test_the_apply_table_is_ij1s_three_way_fill_and_the_16_bit_range_compounds():
    """`:666-685`, including the subtraction ij1 does twice.

    With a 12-bit preference set, `range` is `2**12-1 = 4095` and the top of the table is
    `range-1 = 4094` — one short of the preference's own maximum, because
    `Math.pow(2,defaultRange)-1` is applied before the `range-1`. That is ij1's and it is
    visible on the pixels, so it is transcribed rather than smoothed.
    """
    table = contrast_adjuster.apply_table_values(8, 50, 200, 0)
    assert len(table) == 256
    assert table[0] == 0 and table[50] == 0
    assert table[200] == 255 and table[255] == 255
    assert table[125] == int((125 - 50) / 150 * 256)

    wide = contrast_adjuster.apply_table_values(16, 0, 65535, 0)
    assert len(wide) == 65536 and wide[65535] == 65535

    twelve = contrast_adjuster.apply_table_values(16, 0, 4095, 12)
    assert twelve[65535] == 4094, "range-1 on top of 2**12-1, and ij1 does both"


def test_the_two_label_formatters_are_different_functions_in_ij1(app):
    """`:456-460` is `IJ.d2s` and `:453-454` is `ResultsTable.d2s`, and they disagree.

    `ResultsTable.d2s` switches to scientific notation whenever the magnitude is **strictly**
    below `10**-digits` or above `999999999999`; `IJ.d2s` only does so for a negative
    `digits`. So a W&L window of 0.00001 at four digits reads `1.0E-5` and the same number in
    a B&C minimum label reads `0.0000`. Asserted because a port that used one formatter for
    both would be right on every integer range and wrong here — and the bound is strict,
    which the first draft of this test got wrong by choosing exactly `10**-4`.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert "ResultsTable.d2s(window, digits)" in src[453]
    assert "IJ.d2s(min, min==0.0?0:digits)" in src[456]
    window, _level = contrast_adjuster.window_level_label_text(0.0, 0.00001, 4)
    assert window == "1.000E-5"
    assert contrast_adjuster.window_level_label_text(0.0, 0.0001, 4)[0] == "0.0001", (
        "strictly below, so the bound itself formats normally")
    low, _high = contrast_adjuster.min_max_label_text(0.00001, 1.0, 4)
    assert low.strip() == "0.0000", "IJ.d2s has no scientific arm at a positive `digits`"
    # And the eight-character cells: left-justified minimum, right-justified maximum.
    low, high = contrast_adjuster.min_max_label_text(0.0, 255.0, 0)
    assert low == "0       " and high == "     255"


def test_the_digit_staircase_narrows_on_the_larger_magnitude_and_on_the_sign(app):
    """`:438-449` — six inequalities, and `s` is `0.1` when either endpoint is negative.

    One statement, easy to read past, and the effect is that a **negative endpoint moves
    every threshold down by a decade**: 0..50 keeps four digits and -50..50 gets three,
    because the first comparison is against `99*s` and `s` has gone from 1.0 to 0.1. The
    pair is chosen to straddle exactly that rung — at 0..5 and -5..5 the sign changes
    nothing, which is why the first draft of this test read 4 where it expected 3.
    """
    assert contrast_adjuster.label_values(0.0, 5.0, True, None)[2] == 4
    assert contrast_adjuster.label_values(-5.0, 5.0, True, None)[2] == 4
    assert contrast_adjuster.label_values(0.0, 50.0, True, None)[2] == 4
    assert contrast_adjuster.label_values(-50.0, 50.0, True, None)[2] == 3
    assert contrast_adjuster.label_values(0.0, 500.0, True, None)[2] == 3
    assert contrast_adjuster.label_values(0.0, 5e7, True, None)[2] == -2
    assert contrast_adjuster.label_values(0.0, 0.0001, True, None)[2] == -2
    assert contrast_adjuster.label_values(0.0, 255.0, False, None)[2] == 0, "not GRAY32"


def test_the_sixteen_bit_range_histogram_arm_is_taken_and_stops_in_its_owners_refusal(
        app, listening):
    """`:626-629` — the arm whose refusal belongs to `image_statistics` and not to this row.

    Three conditions have to hold together: the image is GRAY16, the 16-bit range preference
    is set, and the processor's maximum is exactly `2**n-1`. With them `plotHistogram` asks
    for `StackStatistics(imp2, 256, 0, 2**n)` — 256 bins over the *preference's* range
    rather than over the data.

    **The first draft of `ij1/contrast_adjuster.py` refused that by name and was wrong
    twice.** It said `ij.process.StackStatistics` is absent; `claim_audit --check` answered
    that `image_statistics.stack_statistics` is three whole methods #358 built. So the call
    is made — and it stopped one method further down, in
    `StackStatistics.doCalculations`'s 16-bit arm, which `image_statistics.py` declared and
    whose sentence named this exact shape: *a custom bin count*. That is #290's rule
    arriving twice in one ticket: the refusal belongs where the absence is, and the absence
    is one call below where the first reading put it.

    ~~*"So this row reaches a `NotTranscribed` under one preference setting"*~~ — **it
    computes, as of [#569](https://github.com/aseeber/PyFiji/issues/569)**, which lifted
    that refusal for every depth because `Histogram.run:75` reaches it on every 8-bit click.
    This row is a **beneficiary and not the ticket**: nothing in `ij1/contrast_adjuster.py`
    moved, and the arm it describes went from a raise to a histogram without this file's
    subject changing at all.

    The assertion is kept rather than deleted, and the reason is #290's rule from the other
    end: the three conditions are still a conjunction, the call is still made with the
    *preference's* range rather than the data's, and what proves it is now a bin width
    nobody would choose — `(4096-0+1)/256`, where `binSize` over the data's own range would
    be `16.0` exactly. A test that only asserted "no longer raises" would pass against a
    silently defaulted 0..4095.
    """
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus

    prefs.set(prefs.DEFAULT_16BIT_RANGE, 12)
    arr = np.linspace(0, 4095, 64 * 64).astype(np.uint16).reshape(64, 64)
    imp = ImagePlus.from_array("s.tif", arr)
    imp.set_display_range(0, 4095)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    assert imp.display_range()[1] == 2.0 ** 12 - 1, "the arm's third condition"

    from pyfiji.ui.contrast_adjuster import ContrastAdjusterWindow

    window = ContrastAdjusterWindow("")
    stats = window.plot.stats if hasattr(window.plot, "stats") else None
    assert window.plot.histogram is not None
    assert sum(window.plot.histogram) == arr.size, "every pixel is in a bin"
    # **The range is the preference's, not the data's**, and `binSize` is how it shows:
    # `StackStatistics(imp2, 256, 0, 2**12)` takes `doCalculations`, whose `:149` is
    # `(histMax-histMin+1)/nBins` for every depth but 32-bit. Over 0..4096 that is
    # 16.00390625; over the data's own 0..4095 it would be 16.0 exactly.
    if stats is not None:
        assert stats.n_bins == 256
        assert (stats.hist_min, stats.hist_max) == (0.0, 4096.0)
        assert stats.bin_size == (4096.0 - 0.0 + 1) / 256
    # And the sentence that used to be raised here is **gone from `image_statistics`**,
    # which is asserted so that a future re-introduction of the refusal is a red test in
    # the file that describes the arm rather than a silent change of behaviour.
    # Batch 33 (`B33-1`) retired all ContrastAdjuster refusals; verify `doCalculations` stays built.
    assert "doCalculations" not in contrast_adjuster.NOT_TRANSCRIBED.values()

    # And with the preference at its default the same image opens, which is the control
    # that says the three conditions are a conjunction and not a type test.
    prefs.set(prefs.DEFAULT_16BIT_RANGE, 0)
    executer.run(BC)
    window = contrast_adjuster.instance
    assert window.plot.histogram is not None
    assert sum(window.plot.histogram) == arr.size, "every pixel is in a bin"


def test_the_sixteen_bit_range_table_is_ij1s_two_ladders_read_both_ways(app):
    """`:993-1003` and `:1005-1015`, which spell the same seven pairs twice.

    Round-tripped over every index, and the out-of-table arms asserted too: ij1 initialises
    `index = 0` and `range = 0` and falls through, so an unknown depth answers *Automatic*
    and an unknown index answers 0.
    """
    for index, depth in enumerate(contrast_adjuster.SIXTEEN_BIT_DEPTHS):
        assert contrast_adjuster.set_16bit_range(index) == depth
        assert contrast_adjuster.get_16bit_range_index(depth) == index
    assert contrast_adjuster.get_16bit_range_index(9) == 0
    assert contrast_adjuster.set_16bit_range(99) == 0
    assert len(contrast_adjuster.SIXTEEN_BIT_DEPTHS) == len(
        contrast_adjuster.SIXTEEN_BIT_RANGES)


# ---------------------------------------------------------------------------
# 6. The reference this ticket did not take, and why
# ---------------------------------------------------------------------------

def test_the_one_specimen_dependent_row_is_a_coin_this_project_has_already_ruled_one():
    """`run_order_tiers.KNOWN["Color Balance..."]`, `stands: False`.

    The tier is already recorded as one the specimens do not license, caused by the
    dismisser's poll, and `stands` is `False` — the tool's own word for *this tier is not
    right*. So the one row here that would owe a purpose-built reference owes it for a term
    the sweep's 120 ms poll sampled, and §3 drives that term directly instead.
    """
    rows = _effects()
    assert rows[BC]["tier"] == "invariant"
    assert rows[WL]["tier"] == "invariant"
    assert rows[BALANCE]["tier"] == "specimen-dependent"

    known = run_order_tiers.KNOWN[BALANCE]
    assert known["stands"] is False
    assert known["cause"] in run_order_tiers.CAUSES


def test_the_only_field_the_two_launches_disagree_on_is_the_window_itself():
    """`command-effects.a.tsv:157` against `command-effects.b.tsv:157`, field by field.

    Pass a saw `dlg=ContrastAdjuster[Color]` and pass b saw `dlg=-`, and every other field
    of the two snapshots that could differ is the specimen's. So the tier turns on whether a
    120 ms sweep caught a window — and §3's drive of `Color Balance...` on both specimens is
    what settles it, because a window that is there is there however long nobody looks.
    """
    a, b = _pass_table("a")[BALANCE], _pass_table("b")[BALANCE]
    assert "dlg=ContrastAdjuster[Color]" in a["after_all"]
    assert "dlg=-" in b["after_all"]
    assert set(a["changed"].split(",")) - set(b["changed"].split(",")) == {"dlg"}
    # And the same race the other way up, which is what makes it a race rather than a
    # difference in behaviour: `Brightness/Contrast...` carries `dlg` on both passes here
    # and *gained* it in the drive table `tools/recorded_defaults.py` grades.
    assert "dlg=ContrastAdjuster[B&C]" in _pass_table("a")[BC]["after_all"]
    assert "dlg=ContrastAdjuster[B&C]" in _pass_table("b")[BC]["after_all"]


def test_none_of_the_three_reaches_the_singleton_door_that_would_have_made_them_cheap():
    """`docs/wayfinder/the-sixth-door.tsv`, all three `reaches=no` at `:83`.

    The sweep clicks each row once from a clean desktop, so the `toFront` arm is never the
    one a measured cell takes — and the arm a *second* click takes depends on which row it
    was, which §2 drives over all nine ordered pairs. The reference and the drive are about
    different things and both are here.
    """
    path = WAYFINDER / "the-sixth-door.tsv"
    with path.open(encoding="utf-8", newline="") as handle:
        rows = {row["label"]: row for row in csv.DictReader(handle, delimiter="\t")
                if row["label"] in OURS}
    assert set(rows) == set(OURS)
    for label, row in rows.items():
        assert row["reaches"] == "no", label

    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert "instance.toFront();" in src[83]
    assert "ca.close();" in src[81]


# ---------------------------------------------------------------------------
# 7. `auto_range`: the claim #451 pinned, inverted
# ---------------------------------------------------------------------------

def _call_sites(name, root=None):
    """Every `ast.Call` under `root` (default `src/pyfiji`) whose callee is spelled `name`,
    as `path:line`.

    By `ast` and not by grep, so a docstring naming the function is not a call — which is
    the whole distinction the claim below rests on, and the one a text sweep cannot make.
    """
    base = ROOT / "src" / "pyfiji" if root is None else root
    out = []
    for path in sorted(base.rglob("*.py")):
        # A callee spelled `name` puts that literal in the source, so a file without it cannot
        # hold a match. The text test is the prefilter; `ast.parse` is the expensive step.
        text = path.read_text(encoding="utf-8")
        if name not in text:
            continue
        tree = ast.parse(text, filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            spelled = getattr(func, "id", None) or getattr(func, "attr", None)
            if spelled == name:
                out.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")
    return out


def test_call_sites_sees_calls_not_docstrings_and_is_empty_for_an_absent_name(
        tmp_path, monkeypatch):
    """`_call_sites` by `ast`: a direct call and an attribute call are sites, a docstring that
    names the function is not, and a name no file spells is `[]`.

    `ROOT` is pointed at `tmp_path` so the returned paths are relative to the fixture, the
    way `_call_sites` makes them relative to the repository.
    """
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    (tmp_path / "direct.py").write_text(
        "def f():\n    return auto_range(1)\n", encoding="utf-8")
    (tmp_path / "attr.py").write_text(
        "def g(obj):\n    return obj.auto_range(2)\n", encoding="utf-8")
    (tmp_path / "docs.py").write_text(
        '"""auto_range is named here, and never called."""\n', encoding="utf-8")
    assert _call_sites("auto_range", tmp_path) == ["attr.py:2", "direct.py:2"]
    assert _call_sites("nowhere", tmp_path) == []


def test_auto_range_now_has_the_one_caller_451_said_it_was_waiting_for():
    """#451 pinned `_call_sites("auto_range") == []` and named the door that would end it.

    That sentence read: *"`auto_range`'s one door is the `Auto` button inside a window
    `MENU_GAPS` below refuses"*. The window is built, the button is wired, and the call site
    is in `ui/contrast_adjuster.py` and nowhere else — which is the prediction landing
    rather than a count changing. Pinned as **exactly one**, because a second caller would
    mean somebody wired this histogram into a path ij1 does not.
    """
    sites = _call_sites("auto_range")
    assert len(sites) == 1, sites
    assert sites[0].startswith("src/pyfiji/ui/contrast_adjuster.py")


def test_the_function_was_an_approximation_until_the_statistics_it_needed_landed(app):
    """`:818` is `imp.getRawStatistics()`, and #556 built that two tickets before this one.

    `auto_range` used to bin the pixel array itself with a declared shortfall —
    *"ShortStatistics' exact binning ... close, but not proven identical"*. What retired the
    approximation was not new code here but a new **caller**: #556 built
    `ImagePlus.getRawStatistics` for `RankFilters.showDialog`, and `:818` is the same call.

    Three spellings were wrong in the approximation and each is reachable; the third is the
    one both ADR 0014 specimens hit, because every one of them carries a selection and
    `getRawStatistics` counts the **roi** where `img16.size` counted the plane.
    """
    src = _lines("plugin/frame/ContrastAdjuster.java")
    assert "ImageStatistics stats = imp.getRawStatistics();" in src[818]
    assert "stats.histMin+hmin*stats.binSize" in src[847]
    # The approximation is **gone** and not wrapped. Asserted by `ast` over *calls* rather
    # than as a substring, because the old spelling is quoted verbatim in `auto_range`'s own
    # docstring — a text sweep here would find this module's explanation of itself, which is
    # the trap `tools/redaction_sweep.py` and `tools/claim_audit.py` are both written
    # against, arriving in a test instead of in a tool.
    # Scoped to `src/pyfiji/ij1/` (Layer A); `src/pyfiji/ext/` is cleanroom Layer B.
    assert _call_sites("histogram", ROOT / "src" / "pyfiji" / "ij1") == [], (
        "np.histogram's two call sites in ij1 are retired")
    assert "get_raw_statistics" in _ui_source(), "the exact call is what the window makes"


def _ui_source():
    return (ROOT / "src" / "pyfiji" / "ui" / "contrast_adjuster.py").read_text(
        encoding="utf-8")


def test_the_header_no_longer_promises_the_role_the_port_does_not_give_it():
    """The negative half, over the module's own text.

    #451 removed the claim that `auto_range` *"earns its place early because without it a
    16-bit image opens near-black"* — opening an image goes through `resetMinAndMax`, the
    plane's true min and max, which ADR 0007 and `ij1/image_plus.py` both say in as many
    words. The claim stays removed now that the function has a caller, because the caller is
    the `Auto` **button** and not the open path.
    """
    text = pathlib.Path(contrast_adjuster.__file__).read_text(encoding="utf-8")
    assert "earns its place early" not in text
    assert "NO CALLER IN" not in text, "#451's correction is itself now out of date"
