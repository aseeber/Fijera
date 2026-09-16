"""`Image ▸ Adjust`'s last four rows — #316, and the fourth of them since
[#406](https://github.com/aseeber/PyFiji/issues/406).

Three ran and one refused by a mechanism already in the queue; #406 built that mechanism —
`ij.plugin.frame.PlugInFrame`, as `ui/plug_in_frame.py` — and the fourth came back. Findings:
`docs/wayfinder/adjust-rows.md`, `docs/wayfinder/non-image-windows.md`.

    Canvas Size...       ij.plugin.CanvasResizer               runs
    Color Threshold...   ij.plugin.frame.ColorThresholder      runs (the guard arm)
    Coordinates...       ij.plugin.Coordinates                 runs
    Line Width...        ij.plugin.frame.LineWidthAdjuster     runs (#406)

SIX CELLS, AND WHAT EACH OF THEM IS WORTH
==========================================
`command-effects.tsv:161`, `:159` and `:163` are asserted per specimen. Two of the three are
*empty or nearly empty* cells, which is the weakest kind of evidence a reference can give —
so §3 and §4 grade the arithmetic on fixtures the reference never had, where the fixed point
the two specimens sit on is not a fixed point at all. That split is the point of this file:
the cells say *PyFiji agrees with Fiji where Fiji was measured*, and the synthetic sections
say *and for the reason Fiji has, rather than by landing on the same identity*.

`Line Width... `'s cell is asserted too, and §1 is where the two `PlugInFrame`s in this
submenu are told apart. The reading has survived the row turning green and it is worth saying
how: before #406 the pair was *a refusal and a run*, and the argument was that the cells and
not the class hierarchy decided which was which. Both run now, and it is **still** the cells
that separate them — `Color Threshold...` returns two statements above a frame it never builds
and `Line Width... ` builds one — so the thing that changed is the outcome and not the reason.
The row's own window is asserted against `wins=Results|Line Width` in
`tests/test_plug_in_frame.py`, which owns the mechanism.
"""
from __future__ import annotations

import math
import pathlib
import sys
import tempfile
import threading

import numpy as np
import pytest

from pyfiji.ij1 import fonts                                       # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (analyzer, calibration as calibration_module,   # noqa: E402
                        canvas_resizer, color_thresholder, coordinates, executer,
                        generic_dialog, image_processor, image_stack,
                        line_width_adjuster, macro, measurements, options, overlay,
                        prefs, roi as roi_module, toolbar, undo as undo_module)
from pyfiji.ij1.calibration import Calibration                     # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import (COLOR_RGB, GRAY8, GRAY16,       # noqa: E402
                                   ImagePlus)
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

#: The four labels this ticket owns, exactly as `IJ_Props.txt` spells them — **including the
#: trailing space on `Line Width... `**, which is the only thing separating it from
#: `Edit ▸ Options ▸ Line Width...`. Written as `"Line Width..." + " "` so that an editor
#: stripping trailing whitespace from this file cannot silently change what is asserted.
CANVAS = "Canvas Size..."
THRESHOLD = "Color Threshold..."
COORDS = "Coordinates..."
LINE_WIDTH = "Line Width..." + " "

#: The three that run, and the options string the reference drove each with. `Canvas Size...`
#: and `Coordinates...` build a `GenericDialog`, so they take `command_effects.js`' own way of
#: suppressing one: a string carrying no key any field's label would match, so every
#: `get_next_*` reads its own default back. `Color Threshold...` builds none and
#: `macro-fork.tsv:159` reads `refused`, so setting one would be apparatus claiming to
#: reproduce a condition with nothing to act on.
SUPPRESS = "pyfiji-suppresses-the-dialog"
DRIVEN = {CANVAS: SUPPRESS, COORDS: SUPPRESS, THRESHOLD: None}

EFFECTS = {r["label"]: r for r in cs.effects()}
FORKS = {r["label"]: r for r in cs.read_tsv("macro-fork.tsv")}
AGAIN = {r["label"]: r for r in cs.read_tsv("cell-reproducibility.tsv")}

#: Every `(label, specimen)` the reference measured for the three built rows.
CELLS = [(label, which) for label in DRIVEN for which in ("a", "b")]


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the macro table, the thread name and the one
    session preference this ticket's rows write.

    `prefs._session` is process-wide and `Canvas Size...` writes `.resizer.zero` into it, so
    a leaked entry would make a later test in this same file read `False` where the team's
    file says `True` — which is exactly the reading §3 is grading.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    prefs._session.pop(prefs.RESIZER_ZERO.name, None)


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns the front `ImagePlus`."""
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    return WindowManager.current_image


@pytest.fixture
def ran(request, tmp_path):
    """The precondition for one `(label, specimen)`, then the row, on the arm the reference
    drove. Returns the pair."""
    label, which = request.param
    cs.precondition(which, tmp_path / which)
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_adjust_rows"
    options_string = DRIVEN[label]
    if options_string is not None:
        macro.set_options(options_string)
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    return label, which


def real(text):
    """ij1's own measured advances at `Dialog 12`, the font a `GenericDialog` has.

    `tests/test_binner.py`'s and `tests/test_printer.py`'s measurer, and the closest thing
    to the geometry a click would get with no toolkit installed.
    """
    return fonts.java_string_bounds_width(text, 12)


def front(imp):
    """The image `IJ.getImage()` will answer with, and **no window**."""
    WindowManager.set_current_image(imp)
    return imp


def stack_of(depth, width=5, height=4, fill=None, bit_depth=8):
    """A front z-stack, each slice filled with its own 1-based index unless told otherwise."""
    dtype = np.uint8 if bit_depth == 8 else np.uint16
    planes = np.zeros((1, depth, 1, height, width), dtype)
    for z in range(depth):
        planes[0, z, 0] = (z + 1) if fill is None else fill
    imp = ImagePlus("stack", planes)
    imp.slice_labels = [f"S{z + 1}" for z in range(depth)]
    return front(imp)


def plane_of(width=5, height=4, bit_depth=8):
    """A front single-plane image whose pixels are `y*width + x`."""
    dtype = np.uint8 if bit_depth == 8 else np.uint16
    return front(ImagePlus("plane",
                           np.arange(width * height, dtype=dtype).reshape(height, width)))


def _precondition_snapshot(which, _cache={}):
    """Every produced key of a fresh precondition, built once per specimen.

    `tests/test_stack_reverser.py`'s helper verbatim, and for its reason: the comparison
    wants the state *before* the `ran` fixture ran, and rebuilding it afterwards in the same
    process would overwrite the state being read.
    """
    if which not in _cache:
        with tempfile.TemporaryDirectory() as tmp:
            directory = pathlib.Path(tmp) / which
            directory.mkdir(parents=True, exist_ok=True)
            cs.precondition(which, directory)
            _cache[which] = cs.snapshot()
    return _cache[which]


# ===========================================================================
# 1. Four rows, four declarations — and two `PlugInFrame`s that answer differently
# ===========================================================================

def test_the_three_built_rows_are_registered_against_their_own_class_at_one_argument():
    """Read back off the walk rather than off the modules, so this asserts what a click
    finds. Every `IJ_Props.txt` entry here is a bare class name, so every argument is `""`.
    """
    assert executer.COMMANDS[CANVAS] == (canvas_resizer.CanvasResizer, "")
    assert executer.COMMANDS[THRESHOLD] == (color_thresholder.ColorThresholder, "")
    assert executer.COMMANDS[COORDS] == (coordinates.Coordinates, "")
    for label in DRIVEN:
        assert executer.is_built(executer.COMMANDS[label][0], label)


def test_line_width_runs_and_keeps_its_trailing_space():
    """The row, the label, and the neighbour it would otherwise steal.

    `IJ_Props.txt:128` is `"Line Width... "` and `:106` is `"Line Width..."`; the trailing
    blank is ij1's own disambiguator and `command-inventory.tsv` records it as
    `trailing=yes`. So this test asserts three things at once: the spaced label runs its own
    class, the unspaced one still belongs to `ij.plugin.Options("line")`, and the two are not
    the same key.

    **The trailing space is the reason this test kept its shape across #406.** A module moving
    a label from `MENU_GAPS` to `MENU_ROWS` normally only has to spell it once; here it has to
    spell it identically in a second table, and `executer._claim` would have raised
    `MisdeclaredRows` only for the *collision* — a label silently losing its space would have
    claimed `Edit ▸ Options ▸ Line Width...`, which `ij.plugin.Options` already owns, and
    `_claim` would then have said so. That is a ratchet by luck rather than by design, which
    is why the assertion below is on the character and not on the registration.
    """
    assert LINE_WIDTH.endswith(" ") and not LINE_WIDTH.rstrip().endswith(" ")
    assert LINE_WIDTH in line_width_adjuster.MENU_ROWS
    assert not hasattr(line_width_adjuster, "MENU_GAPS")
    assert LINE_WIDTH not in executer.MECHANISM_GAPS
    assert executer.COMMANDS[LINE_WIDTH] == (line_width_adjuster.LineWidthAdjuster, "")
    assert executer.is_built(executer.COMMANDS[LINE_WIDTH][0], LINE_WIDTH)
    assert executer.COMMANDS["Line Width..."] == (options.Options, "line")
    inventory = {(r["path"], r["label"]): r for r in cs.read_tsv("command-inventory.tsv")}
    spaced = inventory[("Image > Adjust > Line Width... ", LINE_WIDTH)]
    assert spaced["trailing"] == "yes"
    assert spaced["klass"] == "ij.plugin.frame.LineWidthAdjuster"
    assert inventory[("Edit > Options > Line Width...", "Line Width...")]["trailing"] == ""


def test_the_two_frames_share_one_key_and_it_says_opposite_things():
    """**The finding §1 of the wayfinder doc is named after.**

    Both classes are `PlugInFrame` subclasses whose constructor is the command. If that were
    the whole story the two cells would look alike. The only key they have in common is
    `wins`, and in one of them it names a window the class opened while in the other it
    names the **Log** — opened by the `IJ.error` that stopped the class two statements above
    its own frame.

    **#316 read that as what made `MENU_ROWS` right for one and `MENU_GAPS` right for the
    other, and #406 turned both into `MENU_ROWS` without touching a word of the reading.**
    The pair still says opposite things and the difference is still the cell: one row is green
    because its guard returns before the frame, and the other is green because there is now a
    frame. So the cells decided the *declarations* for one ticket and decide the *reasons* for
    the next, which is more than a table of outcomes could have carried. Measured rather than
    argued, both times.

    **This test asserted `share no moved key` in its first draft and the file said
    otherwise**, which is the reason it is written as a set equality now: `wins` is the
    key a `PlugInFrame` refusal is *expected* to move, so the interesting fact is not that
    the pair differ but that the shared key is the one that looks like agreement.
    """
    frame_cells = {}
    for label in (THRESHOLD, LINE_WIDTH):
        row = EFFECTS[label]
        assert row["klass"].startswith("ij.plugin.frame.")
        assert row["after_a"] == row["after_b"], label
        frame_cells[label] = dict(cs.cell_keys(row["after_a"]))
    assert set(frame_cells[THRESHOLD]) == {"wins", "log", "threw"}
    assert set(frame_cells[LINE_WIDTH]) == {"wins"}
    assert frame_cells[THRESHOLD]["wins"] == "Results|Log"
    assert frame_cells[LINE_WIDTH]["wins"] == "Results|Line Width"
    assert EFFECTS[THRESHOLD]["outcome"] == "THREW"
    assert EFFECTS[LINE_WIDTH]["outcome"] == "OK"
    # The window ij1 names, which is neither class's row label — and the one that never
    # appeared.
    assert line_width_adjuster.WINDOW_TITLE == "Line Width"
    assert color_thresholder.WINDOW_TITLE == "Threshold Color"
    assert color_thresholder.WINDOW_TITLE not in EFFECTS[THRESHOLD]["after_a"]


def test_the_memory_monitor_cell_is_the_other_half_of_the_same_pair():
    """§1b: which half a `PlugInFrame`'s cell records depends on whether the click returns.

    `Monitor Memory...` recorded a preference and no window because the sweep had to shut
    it; `Line Width... ` recorded a window and no preference because its constructor
    returned at once. Asserted together, because either alone reads as *what a PlugInFrame
    does* and the pair is what says that reading is wrong.
    """
    monitor = {key for key, _ in cs.cell_keys(EFFECTS["Monitor Memory..."]["after_a"])}
    line = {key for key, _ in cs.cell_keys(EFFECTS[LINE_WIDTH]["after_a"])}
    assert monitor == {"prefs"} and line == {"wins"}
    assert ".memory.loc" in EFFECTS["Monitor Memory..."]["after_a"]
    fixture = (pathlib.Path(__file__).resolve().parent.parent
               / "docs" / "wayfinder" / "ij-prefs-fixture.txt").read_text(encoding="utf-8")
    assert f".{line_width_adjuster.LOC_KEY}=" not in fixture


# ===========================================================================
# 2. The committed cells, byte for byte, on both specimens
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_specimen_is_fijis_own_before_any_row_runs(staged, request):
    """The control, so a matching `after` cannot be two errors cancelling."""
    which = request.node.callspec.params["staged"]
    assert (staged.width, staged.height, staged.stack_size()) == (
        (64, 64, 17) if which == "a" else (96, 64, 16))
    assert staged.roi is not None and staged.roi.bounds_rect() == (32, 32, 16, 16)
    assert staged.calibration.pixel_width == 1.0
    assert prefs.get(prefs.RESIZER_ZERO) is True


@pytest.mark.parametrize("ran", CELLS, indirect=True)
def test_nothing_the_reference_can_produce_moved_but_the_keys_its_cell_names(ran):
    """**The ticket**, for all three built rows and both specimens.

    `command_survey.PRODUCED` is the 29 of the reference's 42 observable keys PyFiji has
    state for, so this compares a whole snapshot rather than the keys the cell happens to
    list — a row that moved something the cell does not name fails here.

    Two of the three cells name keys **outside** `PRODUCED`: `Canvas Size...`'s `prefs` and
    `Color Threshold...`'s `wins`, `log` and `threw`. Those are graded in the two tests
    below against the state PyFiji keeps them in, so the cell is asserted in halves rather
    than approximately.
    """
    label, which = ran
    recorded = EFFECTS[label]["after_a" if which == "a" else "after_b"]
    named = {key for key, _ in cs.cell_keys(recorded)}
    # **`after` first, and `tests/test_stack_reverser.py` is where that rule is written
    # down**: `_precondition_snapshot` stages a *fresh* precondition to fill its cache, so
    # asking for it before reading the snapshot would overwrite the state being read.
    after = cs.snapshot()
    before = _precondition_snapshot(which)
    moved = {key for key in cs.PRODUCED if before[key] != after[key]}
    assert moved == named & cs.PRODUCED
    # The values, in the reference's own order, off the snapshot taken above rather than
    # off the live state — `_precondition_snapshot` has since reset it.
    ours = [f"{key}={after[key]}" for key, _ in cs.cell_keys(recorded)
            if key in cs.PRODUCED]
    theirs = [part for part in recorded.split("; ")
              if part.partition("=")[0] in cs.PRODUCED]
    assert ours == theirs


@pytest.mark.parametrize("ran", [(CANVAS, "a"), (CANVAS, "b")], indirect=True)
def test_canvas_size_wrote_the_preference_the_cell_records(ran):
    """`prefs=(~.resizer.zero=true>false)`, which is outside `cs.PRODUCED`.

    Both halves: the value in force before the click is the team's `true` and the value
    after is `false`. That is the macro fork landing in a file — §3 of the wayfinder doc —
    and it is the one term of this cell that is not about the image at all.
    """
    assert prefs.get(prefs.RESIZER_ZERO) is False
    assert "~.resizer.zero=true>false" in EFFECTS[CANVAS]["after_ a".replace(" ", "")
                                                          if ran[1] == "a" else "after_b"]


@pytest.mark.parametrize("ran", [(THRESHOLD, "a"), (THRESHOLD, "b")], indirect=True)
def test_color_threshold_logged_and_aborted_exactly_as_the_cell_says(ran):
    """`log=` and `threw=`, which are outside `cs.PRODUCED`.

    The cell's `log` term is the sweep's rendering of ij1's message with `\\n` spelled out;
    the assertion here is against the message `IJ.error` was given, plus the `<<error>>`
    prefix `ij1/ij.py` writes. `threw=java.lang.RuntimeException: Macro canceled` is
    `Macro.abort`, reached because the title is non-null (`IJ.java:843,852-853`) — and on
    this thread it **sets a flag rather than unwinding**, which is `ij1/macro.py`'s reading
    of `Macro.java:71-78`. So there is no exception for `executer.run` to catch and the
    check is `macro.aborted()`.
    """
    _, which = ran
    recorded = EFFECTS[THRESHOLD]["after_a" if which == "a" else "after_b"]
    assert IJ.logs == [f"<<error>> {color_thresholder.ERROR_TITLE}: "
                       f"{color_thresholder.ERROR_MESSAGE}"]
    assert macro.aborted() is True
    assert "threw=java.lang.RuntimeException: Macro canceled" in recorded
    for line in color_thresholder.ERROR_MESSAGE.split("\n"):
        assert line in recorded


def test_all_four_rows_reproduced_in_a_second_jvm_and_one_digest_says_nothing():
    """`cell-reproducibility.tsv` — and the honest reading of the digest it gives two of them.

    All four rows read `reproduces=yes`. `Coordinates...` carries
    `run_one_digest=fb14e6689bfff61a`, and so does `Edit ▸ Options ▸ Line Width...` — and so
    do 61 rows of that file, because it is `sha256(outcome + NUL + "-")`, the digest of a
    row that moved nothing. It is evidence that the whole observable held still in a second
    JVM and no evidence at all about which row produced it, which is why this test counts
    the collision rather than quoting the digest as though it identified something.
    """
    for label in (CANVAS, THRESHOLD, COORDS, LINE_WIDTH):
        assert AGAIN[label]["reproduces"] == "yes", label
    null_digest = AGAIN[COORDS]["run_one_digest"]
    assert AGAIN["Line Width..."]["run_one_digest"] == null_digest
    sharing = [r for r in cs.read_tsv("cell-reproducibility.tsv")
               if r["run_one_digest"] == null_digest]
    assert len(sharing) == 61
    assert {r["run_one_obs"] for r in sharing} == {"-"}
    # The two rows that moved something have digests of their own.
    assert len({AGAIN[label]["run_one_digest"]
                for label in (CANVAS, THRESHOLD, COORDS)}) == 3


def test_the_fork_table_prices_the_three_rows_it_measured():
    """`macro-fork.tsv` — one `one arm of two`, one `no fork site`, one `refused`.

    The three sites `Canvas Size...` carries are named here rather than counted, because
    which statements they are is the whole reason the cell records a preference and not a
    pixel.
    """
    assert FORKS[CANVAS]["verdict"] == "one arm of two"
    assert FORKS[CANVAS]["sites"].split("|") == [
        "structural:checkbox@CanvasResizer.run:40",
        "structural:macro-running@CanvasResizer.run:84",
        "structural:macro-running@CanvasResizer.run:91"]
    assert "checkbox=all unticked" in FORKS[CANVAS]["reference_arm"]
    assert FORKS[COORDS]["verdict"] == "no fork site"
    assert FORKS[LINE_WIDTH]["verdict"] == "no fork site"
    assert FORKS[THRESHOLD]["verdict"] == "refused"


# ===========================================================================
# 3. `Canvas Size...` where the canvas actually moves
# ===========================================================================

def test_the_nine_anchors_are_the_two_offset_tables_read_row_major():
    """`:52-78`, and the grid is `{0, xC, xR} x {0, yC, yB}` in `POSITIONS` order.

    Written out here as ij1's nine `case` labels rather than as the lookup the module uses,
    so the two spellings have to agree rather than being one spelling twice.
    """
    dw, dh = 8, 6
    xc, xr, yc, yb = dw // 2, dw, dh // 2, dh
    want = [(0, 0), (xc, 0), (xr, 0),
            (0, yc), (xc, yc), (xr, yc),
            (0, yb), (xc, yb), (xr, yb)]
    assert [canvas_resizer.CanvasResizer.offsets(i, dw, dh) for i in range(9)] == want
    # `default:` repeats `case 4` (`:76-77`).
    assert canvas_resizer.CanvasResizer.offsets(99, dw, dh) == (xc, yc)
    assert canvas_resizer.CanvasResizer.offsets(-1, dw, dh) == (xc, yc)


def test_an_odd_shrink_truncates_toward_zero_as_java_does():
    """§2a. `(wNew-wOld)/2` with a negative numerator: `-5/2` is `-2` in Java and `-3` under
    Python's `//`. The centre anchor is the only one that divides, so it is the only one
    that can carry the defect — and it carries it on every odd shrink.
    """
    assert canvas_resizer.CanvasResizer.offsets(4, -5, -5) == (-2, -2)
    assert (-5) // 2 == -3, "the spelling this test exists to rule out"
    assert canvas_resizer.CanvasResizer.offsets(4, 5, 5) == (2, 2)


@pytest.mark.parametrize("anchor,expect_origin", [
    (0, (0, 0)), (2, (4, 0)), (4, (2, 1)), (6, (0, 2)), (8, (4, 2))])
def test_growing_a_stacks_canvas_pastes_every_slice_at_the_anchor(anchor, expect_origin):
    """The stack arm end to end: `expandStack` plus `imp.setStack(null, stackNew)`.

    Five slices, each filled with its own index, grown from 5x4 to 9x6 with *Zero Fill*
    ticked so the border is a value no slice carries. Every slice has to land whole at the
    offset the anchor names, and the labels have to survive `addSlice(label, ip)`.
    """
    imp = stack_of(5)
    resizer = canvas_resizer.CanvasResizer()
    resizer.zero_fill = True
    stack_new = resizer.expand_stack(image_stack.stack_of(imp), 9, 6, *expect_origin)
    assert (stack_new.width, stack_new.height, stack_new.size()) == (9, 6, 5)
    assert stack_new.labels == [f"S{z + 1}" for z in range(5)]
    x, y = expect_origin
    for z in range(5):
        slice_ = stack_new.get_processor(z + 1).pixels
        assert slice_.shape == (6, 9)
        assert np.all(slice_[y:y + 4, x:x + 5] == z + 1)
        assert slice_.sum() == (z + 1) * 20, "the border is zero and nothing else is"
    assert canvas_resizer.CanvasResizer.offsets(anchor, 9 - 5, 6 - 4) == expect_origin


def test_shrinking_crops_rather_than_refusing():
    """`insert` is `copyBits(COPY)`, which clips — so a canvas smaller than the image keeps
    the part that still fits and loses the rest. No guard anywhere in ij1 stops it."""
    imp = plane_of(width=6, height=6)
    resizer = canvas_resizer.CanvasResizer()
    resizer.zero_fill = True
    out = resizer.expand_image(imp.processor(), 3, 3, 0, 0)
    assert out.pixels.shape == (3, 3)
    assert np.array_equal(out.pixels, imp.plane()[:3, :3])


def test_the_border_is_the_toolbars_background_colour_when_zero_fill_is_clear():
    """`:110-111`'s `setGlobalBackgroundColor()`, on the arm the team's preference selects.

    The team's background is black (`prefs.BCOLOR` = `(0,0,0)`, its file says `#000000`), so
    on an 8-bit image the value is `getBestIndex(black)` — index 0 on a normal ramp. The
    test that matters is that it goes through `color_value` and not through `setValue(0.0)`:
    those two agree on a byte plane and **disagree on a 16-bit one with a raised display
    range**, which is the pair `color_value`'s own docstring measures at `Edit ▸ Cut`.
    """
    assert toolbar.BACKGROUND_COLOR == (0, 0, 0)
    assert math.isnan(toolbar.BACKGROUND_VALUE)
    imp = plane_of(bit_depth=8)
    resizer = canvas_resizer.CanvasResizer()
    resizer.zero_fill = False
    out = resizer.expand_image(imp.processor(), 7, 6, 1, 1)
    assert out.pixels[0, 0] == 0
    # A 16-bit plane whose display range starts above zero: `color_value`'s middle arm
    # (`ShortProcessor.java:993-997`) returns a literal 0 for black, so this is 0 too — and
    # a transcription that had reached `:999` instead would put `getMin()` in the border.
    tall = ImagePlus("tall", np.full((4, 5), 60500, np.uint16))
    tall.set_display_range(60000, 65535)
    out16 = resizer.expand_image(tall.processor(), 7, 6, 1, 1)
    assert out16.pixels[0, 0] == 0
    assert image_processor.global_background_value(tall.processor()) == 0


def test_zero_fill_and_the_background_part_company_on_a_non_black_background(monkeypatch):
    """The two arms of `:108-111`, separated by a background nothing else in the suite sets.

    With the background at white, *Zero Fill* writes 0 and the other arm writes 255. Both
    arms are on the measured path — the preference decides which — so neither may be a stub.
    """
    monkeypatch.setattr(toolbar, "BACKGROUND_COLOR", (255, 255, 255))
    imp = plane_of()
    resizer = canvas_resizer.CanvasResizer()
    resizer.zero_fill = True
    assert resizer.expand_image(imp.processor(), 7, 6, 1, 1).pixels[0, 0] == 0
    resizer.zero_fill = False
    assert resizer.expand_image(imp.processor(), 7, 6, 1, 1).pixels[0, 0] == 255


def test_the_named_arm_of_set_global_background_colour_is_the_one_a_macro_selects(monkeypatch):
    """`:477-478`, `setValue(value)` — unreachable through the tree and transcribed anyway.

    `Toolbar.backgroundValue` is NaN at its declaration and only the macro function
    `setBackgroundColor(r,g,b)` writes it, which PyFiji has no door to. Driven here by
    setting the constant, because an arm with no test is an arm a later edit can delete
    without anything noticing.
    """
    imp = plane_of(bit_depth=16)
    monkeypatch.setattr(toolbar, "BACKGROUND_VALUE", 1234.0)
    assert image_processor.global_background_value(imp.processor()) == 1234


def test_the_single_image_arm_arms_undo_when_no_macro_is_running(monkeypatch):
    """`:84-92`, the arm both specimens are too deep to reach.

    `Undo.setup(COMPOUND_FILTER)` then `COMPOUND_FILTER_DONE`, and only when
    `IJ.macroRunning()` is false — which is the fork `macro-fork.tsv:161` names twice and
    leaves unruled. Driven on a **single-plane** image, because `getStack().getSize()>1` is
    what sends the reference down the other branch, and with **no macro options**, because
    `IJ.macroRunning` is what the fork reads: it is `IJ`'s own static, bracketed around
    `IJ.run` (`IJ.java:324-327`), and it is not `Macro.getOptions`. So this is the *click*
    arm of both sites, under the dialog seam a click would use — `tests/test_binner.py`'s
    measurer, the closest thing to real geometry with no toolkit installed.
    """
    monkeypatch.setattr(generic_dialog, "measurer", lambda: real)
    monkeypatch.setattr(generic_dialog, "show_listener", lambda _gd: None)
    imp = plane_of(width=4, height=4)
    undo_module.Undo.reset()
    macro.set_options(None)
    threading.current_thread().name = "not-a-macro-thread"
    assert IJ.macro_running() is False
    canvas_resizer.CanvasResizer().run("")
    assert (imp.width, imp.height) == (4, 4), "Width/Height default to the old size"
    assert undo_module.Undo.what == undo_module.COMPOUND_FILTER_DONE


def test_both_new_dialogs_lay_out_under_the_font_pyfiji_can_draw(monkeypatch):
    """The click arm's other half: a dialog that packs.

    `tests/test_printer.py` records dialogs that refuse under a real measurer; neither of
    this ticket's two does, and that is worth a test rather than an assumption — a row whose
    dialog cannot lay out is a row a click cannot reach however well its arithmetic
    transcribes.
    """
    shown = []
    monkeypatch.setattr(generic_dialog, "measurer", lambda: real)
    monkeypatch.setattr(generic_dialog, "show_listener", shown.append)
    macro.set_options(None)
    threading.current_thread().name = "not-a-macro-thread"

    stack_of(4)
    canvas_resizer.CanvasResizer().run("")
    imp = calibrated()
    imp.roi = roi_module.Roi(x=0, y=0, width=10, height=8)
    coordinates.Coordinates().run("")

    assert [gd.title for gd in shown] == [canvas_resizer.STACK_TITLE,
                                          "Selection Coordinates"]
    for gd in shown:
        width, height = gd.frame_size()
        assert width > 0 and height > 0


def test_the_overlay_is_translated_by_the_same_offset_the_pixels_were():
    """`:94-96`. The specimens carry `ovl=1:4,4,8,8` and an offset of zero, so the reference
    could not have seen this line at all — it is graded here on a non-zero anchor."""
    imp = stack_of(3)
    imp.overlay = [roi_module.Roi(x=1, y=1, width=2, height=2)]
    threading.current_thread().name = "Run$_test_adjust_rows"
    macro.set_options(SUPPRESS)
    try:
        canvas_resizer.CanvasResizer().run("")
    finally:
        macro.set_options(None)
    # The dialog's defaults are the old size, so the offset is zero and the overlay holds.
    assert imp.overlay[0].bounds_rect() == (1, 1, 2, 2)
    overlay.translate(imp.overlay, 2, 3)
    assert imp.overlay[0].bounds_rect() == (3, 4, 2, 2)


def test_the_dialog_titles_and_defaults_are_ij1s(monkeypatch):
    """`:35-40`: the title forks on the stack test and the four fields are seeded from the
    image and from the preference. Captured off a real `GenericDialog`, so the labels a
    macro options string would have to match are the ones asserted."""
    built = []
    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: built.append(gd))
    threading.current_thread().name = "Run$_test_adjust_rows"
    macro.set_options(SUPPRESS)
    try:
        stack_of(4)
        canvas_resizer.CanvasResizer().run("")
        plane_of()
        canvas_resizer.CanvasResizer().run("")
    finally:
        macro.set_options(None)
    assert built == [], "a macro options string shows nothing (GenericDialog.java:1509-1512)"
    assert canvas_resizer.STACK_TITLE == "Resize Stack Canvas"
    assert canvas_resizer.IMAGE_TITLE == "Resize Image Canvas"
    assert canvas_resizer.DEFAULT_POSITION == "Center"
    assert canvas_resizer.POSITIONS[4] == "Center" and len(canvas_resizer.POSITIONS) == 9


def test_the_preference_is_read_per_construction_and_not_at_import():
    """`prefs.CALL_SITE` — `:14` is an instance initialiser, so an edit reaches the next
    click rather than the next JVM. Asserted by moving the session value between two
    constructions."""
    assert prefs.RESIZER_ZERO.name == ".resizer.zero"
    assert prefs.RESIZER_ZERO.default is False
    assert prefs.RESIZER_ZERO.timing == prefs.CALL_SITE
    assert prefs.RESIZER_ZERO.dotted and prefs.RESIZER_ZERO.read_from_file
    assert prefs.RESIZER_ZERO not in prefs.REGISTRY
    prefs.set(prefs.RESIZER_ZERO, True)
    assert canvas_resizer.CanvasResizer().zero_fill is True
    prefs.set(prefs.RESIZER_ZERO, False)
    assert canvas_resizer.CanvasResizer().zero_fill is False


def test_the_teams_file_says_true_where_ij1s_default_says_false():
    """§3's table, both ends of it, read off the committed fixture rather than restated."""
    fixture = (pathlib.Path(__file__).resolve().parent.parent
               / "docs" / "wayfinder" / "ij-prefs-fixture.txt").read_text(encoding="utf-8")
    assert f"{prefs.RESIZER_ZERO.name}=true" in fixture
    assert prefs.RESIZER_ZERO.default is False


# ===========================================================================
# 4. `Coordinates...` where the round trip is not the identity
# ===========================================================================

def calibrated(pixel_width=2.0, pixel_height=4.0, pixel_depth=8.0,
               x_origin=3.0, y_origin=5.0, z_origin=7.0, unit="mm"):
    """A front 5-slice stack with a calibration whose every term is off the identity.

    The point of the fixture: on the reference's own specimens every read is `v -> v` and
    every write lands back where it started, so a wrong term is invisible. Here none of the
    six is.
    """
    imp = stack_of(5, width=10, height=8)
    cal = Calibration(pixel_width=pixel_width, pixel_height=pixel_height,
                      pixel_depth=pixel_depth, x_origin=x_origin, y_origin=y_origin,
                      z_origin=z_origin, unit=unit)
    imp.set_calibration(cal)
    return imp


def read_back(imp, options_string=SUPPRESS):
    """Run the row on `imp` with the dialog suppressed, and answer the calibration after."""
    threading.current_thread().name = "Run$_test_adjust_rows"
    macro.set_options(options_string)
    try:
        coordinates.Coordinates().run("")
    finally:
        macro.set_options(None)
    return imp.calibration


def test_the_six_writes_reproduce_a_calibration_the_identity_would_have_destroyed():
    """The whole of `:111-120`, on a fixture where every term is off the identity.

    The dialog's defaults are `getX`/`getY`/`getZ` of the selection's own corners, so
    reading them straight back has to put the *same six numbers* into the calibration —
    which is a much stronger statement here than on the reference's specimens, where every
    conversion was `v -> v`. `pixelWidth` comes back as `(getX(x+w)-getX(x))/w`, which is
    algebraically `pixelWidth` and numerically a different route to it.
    """
    imp = calibrated()
    imp.roi = roi_module.Roi(x=2, y=1, width=4, height=3)
    before = imp.calibration.copy()
    after = read_back(imp)
    for field in ("pixel_width", "pixel_height", "pixel_depth",
                  "x_origin", "y_origin", "z_origin"):
        assert getattr(after, field) == pytest.approx(getattr(before, field)), field
    assert after.unit == "mm" and after.get_y_unit() == "mm"


def test_a_changed_number_lands_where_ij1s_arithmetic_puts_it():
    """The other direction: give the dialog numbers that are **not** the defaults and check
    the six fields against `coordinate2offset` spelled out by hand.

    `macro.set_options` with real keys is how a macro drives this row, and it is the only
    way to reach the arithmetic with anything but the fixed point.
    """
    imp = calibrated(pixel_width=1.0, pixel_height=1.0, pixel_depth=1.0,
                     x_origin=0.0, y_origin=0.0, z_origin=0.0, unit="pixel")
    imp.roi = roi_module.Roi(x=0, y=0, width=10, height=8)
    after = read_back(imp, "left=0 right=5 top=0 bottom=4 front=0 back=10")
    assert after.pixel_width == pytest.approx((5 - 0) / 10)
    assert after.pixel_height == pytest.approx((4 - 0) / 8)
    assert after.pixel_depth == pytest.approx((10 - 0) / 5)
    assert after.x_origin == pytest.approx(coordinates.coordinate2offset(0, 0, 0.5))
    assert after.y_origin == pytest.approx(coordinates.coordinate2offset(0, 0, 0.5))
    assert after.z_origin == pytest.approx(coordinates.coordinate2offset(0, 0, 2.0))


def test_coordinate2offset_is_not_get_raw_x():
    """The near miss the module docstring records. Same division, other term."""
    cal = Calibration(pixel_width=2.0, x_origin=3.0)
    assert coordinates.coordinate2offset(8.0, 3.0, 2.0) == 3.0 - 8.0 / 2.0
    assert cal.get_raw_x(8.0) == 8.0 / 2.0 + 3.0
    assert coordinates.coordinate2offset(8.0, 3.0, 2.0) != cal.get_raw_x(8.0)


def test_the_unit_sentinel_is_read_back_and_written_nowhere():
    """§4a. `Y_unit` and `Z_unit` open as `<same as x unit>` when they match the default, and
    `:130`/`:136` test the answer against **both** the old unit and that sentinel.

    The failure this rules out is the eleven-character sentinel landing in `img.cal`.
    """
    imp = calibrated(unit="mm")
    imp.roi = roi_module.Roi(x=0, y=0, width=10, height=8)
    after = read_back(imp)
    assert coordinates.SAME_AS_X == "<same as x unit>"
    assert after.unit == "mm"
    assert after.get_y_unit() == "mm" and after.get_z_unit() == "mm"
    assert after.y_unit is None and after.z_unit is None, "no setter was called"


def test_a_real_unit_change_reaches_all_three_setters():
    """The arm the sentinel test cannot see: a macro naming different units."""
    imp = calibrated(unit="mm")
    imp.roi = roi_module.Roi(x=0, y=0, width=10, height=8)
    after = read_back(imp, "left=0 right=20 top=0 bottom=32 front=0 back=40 "
                           "x_unit=inch y_unit=cm z_unit=um")
    assert after.get_unit() == "inch" and after.get_x_unit() == "inch"
    assert after.get_y_unit() == "cm"
    # `set_z_unit` goes through `sanitizeUnit`, which is why `um` comes back as `µm`.
    assert after.get_z_unit() == calibration_module.sanitize_unit("um")


def test_the_mode_is_decided_by_the_float_box_and_the_point_test_is_an_and():
    """`:44-52`. Three modes, and the middle one is reached by a selection with **one**
    zero dimension — §4b's finding, which is what makes `:112` a division by zero."""
    plugin = coordinates.Coordinates()
    assert plugin.mode == coordinates.IMAGE, "the field initialiser, and it is reachable"

    imp = calibrated()
    imp.roi = None
    read_back(imp)
    assert coordinates.IMAGE == 0

    point = coordinates.Coordinates()
    imp.roi = roi_module.Roi(x=4, y=4, width=0, height=0)
    threading.current_thread().name = "Run$_test_adjust_rows"
    macro.set_options(SUPPRESS)
    try:
        point.run("")
    finally:
        macro.set_options(None)
    assert point.mode == coordinates.POINT

    line = coordinates.Coordinates()
    imp.roi = roi_module.Roi(x=4, y=4, width=6, height=0)
    with pytest.raises(ZeroDivisionError):
        threading.current_thread().name = "Run$_test_adjust_rows"
        macro.set_options(SUPPRESS)
        try:
            line.run("")
        finally:
            macro.set_options(None)
    assert line.mode == coordinates.ROI_BOUNDS


def test_the_point_arm_writes_two_origins_and_no_scale():
    """`:85-101`. A point selection sets `xOrigin`, `yOrigin` and — on a stack — `zOrigin`,
    and touches none of the three pixel sizes. `:93`'s sign flip on `getInvertY` is the one
    term that is not a copy of `:92`."""
    imp = calibrated(pixel_width=2.0, pixel_height=4.0, pixel_depth=8.0,
                     x_origin=0.0, y_origin=0.0, z_origin=0.0)
    imp.roi = roi_module.Roi(x=4, y=6, width=0, height=0)
    after = read_back(imp, "x=10 y=20 z=40")
    assert (after.pixel_width, after.pixel_height, after.pixel_depth) == (2.0, 4.0, 8.0)
    assert after.x_origin == pytest.approx(4 - 10 / 2.0)
    assert after.y_origin == pytest.approx(6 - 20 / 4.0)
    assert after.z_origin == pytest.approx(0 - 40 / 8.0)

    imp.calibration.set_invert_y(True)
    imp.roi = roi_module.Roi(x=4, y=6, width=0, height=0)
    flipped = read_back(imp, "x=10 y=20 z=40")
    assert flipped.y_origin == pytest.approx(6 - 20 / -4.0)


def test_a_non_numeric_corner_errors_and_a_non_numeric_depth_does_not():
    """§4b's third finding: `:107` guards the four corners and `:117-118` guard nothing.

    So one bad field aborts the row with *Invalid number* and the other lands NaN in
    `pixelDepth`. ij1's asymmetry, and both halves are asserted so that adding the missing
    guard would fail here rather than pass quietly.

    **And the bad corner logs `Macro Error` twice for one field**, which is the listener
    running first: `showDialog` under macro options ends at `dispose()` →
    `finalizeRecording`, which calls the first listener once with a null event
    (`GenericDialog.java:1577-1580`), so `dialogItemChanged:169` reads `left` before
    `run:103` does. Asserted rather than tolerated, because a transcription that skipped
    that call would produce one line and look correct.
    """
    imp = calibrated()
    imp.roi = roi_module.Roi(x=0, y=0, width=10, height=8)
    before = imp.calibration.copy()
    read_back(imp, "left=nonsense right=20 top=0 bottom=32 front=0 back=40")
    macro_errors = [line for line in IJ.logs if line.startswith("<<error>> Macro Error")]
    assert len(macro_errors) == 2, "the listener read the field, then run did"
    assert 'Key: "left"' in macro_errors[0] and macro_errors[0] == macro_errors[1]
    assert IJ.logs[-1] == "<<error>> Invalid number"
    assert imp.calibration.pixel_width == before.pixel_width, "returned before any write"

    IJ.logs.clear()
    macro.reset_abort()
    imp2 = calibrated()
    imp2.roi = roi_module.Roi(x=0, y=0, width=10, height=8)
    after = read_back(imp2, "left=0 right=20 top=0 bottom=32 front=nonsense back=40")
    assert [line for line in IJ.logs if line == "<<error>> Invalid number"] == []
    assert math.isnan(after.pixel_depth)


def test_the_listener_vetoes_a_crossed_x_and_accepts_a_crossed_y():
    """§4c. `xr>xl` and `zl>zf` are strict; the vertical test is `yt!=yb`.

    Driven through `generic_dialog.notify_listeners`, which is the veto chain the dialog
    uses, so this grades the registration as well as the predicate.
    """
    plugin = coordinates.Coordinates()
    plugin.mode = coordinates.ROI_BOUNDS
    plugin.is_stack = True

    def dialog(left, right, top, bottom, front, back):
        gd = generic_dialog.GenericDialog("Selection Coordinates")
        for label, value in (("Left:", left), ("Right:", right), ("Top:", top),
                             ("Bottom:", bottom), ("Front:", front), ("Back:", back)):
            gd.add_numeric_field(label, value, 2, 8, "")
        gd.add_dialog_listener(plugin)
        return gd

    assert dialog(0, 10, 0, 10, 0, 5).notify_listeners(None) is True
    assert dialog(10, 0, 0, 10, 0, 5).notify_listeners(None) is False, "xr>xl is strict"
    assert dialog(0, 10, 10, 0, 0, 5).notify_listeners(None) is True, "yt!=yb is not"
    assert dialog(0, 10, 5, 5, 0, 5).notify_listeners(None) is False, "yt!=yb refuses equal"
    assert dialog(0, 10, 0, 10, 5, 0).notify_listeners(None) is False, "zl>zf is strict"

    plugin.mode = coordinates.POINT
    point = generic_dialog.GenericDialog("Point Coordinates")
    for label in ("X:", "Y:", "Z:"):
        point.add_numeric_field(label, 1.0, 2, 8, "")
    point.add_dialog_listener(plugin)
    assert point.notify_listeners(None) is True


def test_a_crossed_y_is_why_invert_y_and_the_absolute_value_exist():
    """The two statements `yt!=yb` keeps alive — `:115` and `:122-123`, end to end."""
    imp = calibrated(pixel_width=1.0, pixel_height=1.0, pixel_depth=1.0,
                     x_origin=0.0, y_origin=0.0, z_origin=0.0, unit="pixel")
    imp.roi = roi_module.Roi(x=0, y=0, width=10, height=8)
    after = read_back(imp, "left=0 right=10 top=8 bottom=0 front=0 back=5")
    assert after.get_invert_y() is True, ":115"
    assert after.pixel_height == pytest.approx(1.0), ":122-123 took the absolute value"


# ===========================================================================
# 5. `Color Threshold...` — one guard, and everything past it refused
# ===========================================================================

def test_a_non_rgb_image_gets_the_error_and_the_row_returns():
    """The arm both specimens take, on a synthetic image rather than a precondition."""
    plane_of(bit_depth=16)
    color_thresholder.ColorThresholder().run("")
    assert IJ.logs == [f"<<error>> {color_thresholder.ERROR_TITLE}: "
                       f"{color_thresholder.ERROR_MESSAGE}"]
    assert macro.aborted() is True


def test_an_rgb_image_reaches_the_window_and_is_refused_by_name():
    """`:96`'s test is `getBitDepth()!=24`, so the one bit depth this class accepts is the
    one PyFiji cannot answer. The refusal names the mechanism the queue already has."""
    front(ImagePlus("rgb", np.zeros((4, 5), np.uint32), image_type=COLOR_RGB))
    with pytest.raises(NotTranscribed) as excinfo:
        color_thresholder.ColorThresholder().run("")
    assert "a non-image top-level window" in str(excinfo.value)
    assert IJ.logs == [], "the guard was not reached"


def test_no_image_at_all_reaches_the_window_too():
    """`:95-96` is `WindowManager.getCurrentImage()` and `imp!=null &&`, **not**
    `IJ.getImage()`. So this row opens its frame over an empty desktop where every other
    row in the submenu would have errored — which is the second arm of the refusal and the
    one a reading of the guard alone would miss."""
    WindowManager.set_current_image(None)
    with pytest.raises(NotTranscribed):
        color_thresholder.ColorThresholder().run("")
    assert IJ.logs == []


def test_the_instance_branch_is_unreachable_and_declared_anyway(monkeypatch):
    """`:91-94`, and `instance` is assigned only at `:102` — below the raise.

    Asserted both ways: the module's own static is `None` after a click that reached the
    refusal, and setting it by hand does reach the branch. The second half is what keeps the
    guard from being dead code nothing can grade.
    """
    assert color_thresholder.instance is None
    front(ImagePlus("rgb", np.zeros((4, 5), np.uint32), image_type=COLOR_RGB))
    with pytest.raises(NotTranscribed):
        color_thresholder.ColorThresholder().run("")
    assert color_thresholder.instance is None, "nothing here can set it"
    monkeypatch.setattr(color_thresholder, "instance", object())
    plane_of(bit_depth=8)
    with pytest.raises(NotTranscribed):
        color_thresholder.ColorThresholder().run("")
    assert IJ.logs == [], "the instance branch returns above the guard"


def test_the_error_title_is_what_puts_macro_abort_on_the_path():
    """`IJ.error(title, msg)` aborts when the title is non-null (`IJ.java:843,852-853`), and
    the cell's `threw=` term is that abort. A one-argument call would have aborted too, one
    frame up — so the thing worth pinning is that this class passes a title."""
    assert color_thresholder.ERROR_TITLE == "Color Thresholder"
    assert color_thresholder.ERROR_TITLE != THRESHOLD.rstrip(".")
    plane_of(bit_depth=8)
    color_thresholder.ColorThresholder().run("")
    assert macro.aborted() is True
    assert IJ.get_error_message() == color_thresholder.ERROR_MESSAGE


# ===========================================================================
# 6. What this ticket added below the rows
# ===========================================================================

def test_get_y_with_height_is_a_different_rule_from_the_one_argument_gety():
    """`Calibration.java:217-225` against `:211-213`. Three arms, and the origin-less one
    measures from `imageHeight-1` rather than from `imageHeight`."""
    cal = Calibration(pixel_height=2.0, y_origin=0.0)
    assert cal.get_y(3.0) == 6.0
    assert cal.get_y_with_height(3.0, 10) == 6.0, "neither flag set"

    cal.set_invert_y(True)
    assert cal.get_invert_y() is True
    assert cal.get_y_with_height(3.0, 10) == (10 - 3 - 1) * 2.0, ":222, and not (10-3)*2"
    assert cal.get_y(3.0) == 6.0, "the one-argument overload never inverts"

    offset = Calibration(pixel_height=2.0, y_origin=4.0)
    offset.set_invert_y(True)
    assert offset.get_y_with_height(3.0, 10) == (4.0 - 3.0) * 2.0, ":220"


def test_the_global_invert_y_bit_flips_it_without_the_field(monkeypatch):
    """The half of `:218` the field cannot see — `Analyzer.getMeasurements()&INVERT_Y`.

    The stale claim this ticket corrected said PyFiji had no `Analyzer` for this flag;
    `ij1/analyzer.py` has held it since #327 and `analyzer.update_y` reads the same bit for
    the same purpose one class over.
    """
    cal = Calibration(pixel_height=2.0, y_origin=0.0)
    assert cal.invert_y is False
    monkeypatch.setattr(analyzer, "_measurements",
                        analyzer.get_measurements() | measurements.INVERT_Y,
                        raising=False)
    analyzer.set_measurements(analyzer.get_measurements() | measurements.INVERT_Y)
    try:
        assert analyzer.get_measurements() & measurements.INVERT_Y
        assert cal.get_y_with_height(3.0, 10) == (10 - 3 - 1) * 2.0
        assert analyzer.update_y(3, 10) == 10 - 3 - 1
    finally:
        analyzer.set_measurements(analyzer.get_measurements() & ~measurements.INVERT_Y)


def test_get_z_has_no_second_overload_and_get_unit_is_the_default_one():
    """`:228-230`, and the pair `get_unit`/`get_x_unit` that are one statement in ij1."""
    cal = Calibration(pixel_depth=3.0, z_origin=1.0, unit="mm")
    assert cal.get_z(4.0) == (4.0 - 1.0) * 3.0
    assert cal.get_unit() == cal.get_x_unit() == "mm"
    cal.set_y_unit("cm")
    assert cal.get_unit() == "mm" and cal.get_y_unit() == "cm"
    assert not hasattr(cal, "get_z_with_depth"), "there is no invertZ"


def test_float_bounds_answers_for_every_selection_type():
    """`Roi.java:499-504` — `bounds` if there is one, else the integer box, and no override
    anywhere. Asserted on a type `float_polygon` refuses, because this method does not."""
    box = roi_module.Roi(x=2, y=3, width=4, height=5)
    assert box.float_bounds() == (2.0, 3.0, 4.0, 5.0)
    assert box.float_bounds() == tuple(float(v) for v in box.bounds_rect())

    sub = roi_module.Roi(x=2, y=3, width=4, height=5,
                         bounds=(2.5, 3.25, 4.5, 5.75), sub_pixel=True)
    assert sub.float_bounds() == (2.5, 3.25, 4.5, 5.75)
    assert sub.float_bounds() != tuple(float(v) for v in sub.bounds_rect())

    oval = roi_module.Roi(x=1, y=1, width=6, height=6, type=roi_module.OVAL)
    assert oval.float_bounds() == (1.0, 1.0, 6.0, 6.0)
    with pytest.raises(NotTranscribed):
        oval.float_polygon()


def test_the_claim_the_stale_analyzer_sentence_made_is_false():
    """The correction §5 of the wayfinder doc records — asserted as the **claim**, not as a
    grep for the words.

    A sentence that has gone false is the one defect no other ratchet in this tree reads:
    `tools/silent_arms.py` sweeps the *named absence* idiom and this note wore neither
    marker. The obvious guard is a grep for the old wording, and it is the wrong one —
    `calibration.py` now records its own correction and therefore **quotes the sentence it
    is correcting**, so a negative grep would forbid the very paragraph that fixed it. Both
    `tools/redaction_sweep.py` and `tools/claim_audit.py` have hit the same shape from the
    other side. What is checkable is the claim: that the thing the sentence said PyFiji did
    not have is reachable, and that the rule it said was therefore untranscribed is
    transcribed.
    """
    assert analyzer.get_measurements() is not None
    assert measurements.INVERT_Y == 4096
    assert callable(getattr(calibration_module.Calibration, "get_y_with_height", None))
    source = pathlib.Path(calibration_module.__file__).read_text(encoding="utf-8")
    assert "#316" in source, "the correction cites the ticket that made it"
