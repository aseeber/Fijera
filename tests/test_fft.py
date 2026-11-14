"""One class, five rows, two mechanism names — #324.

`ij.plugin.FFT` looked like the ticket that owes an engine before it can answer anything:
`ij/process/FHT.java` is 662 lines and PyFiji has none of them. Three of its five rows never
reach the transform, and `docs/wayfinder/command-effects.tsv:316-323` recorded that before
this module existed — `Inverse FFT` and `Redisplay Power Spectrum` as `THREW` with one error
line on both specimens, `Swap Quadrants` as `OK` on a square specimen and the same error on
an oblong one.

WHY THIS FILE ENDS IN WHOLE-CELL COMPARISONS AND NEEDS NO REFERENCE OF ITS OWN
==============================================================================

The ticket's *What it owes* says one purpose-built reference, because two of its rows are at
the specimen-dependent tier. It bought none, and the reason is not the loop's refusal to
launch Fiji: the two rows in question are `FFT`, which refuses, and `Swap Quadrants`, whose
whole observable is `img.px` — a stack digest the effect reference already carries on both
specimens, taken off a running Fiji before any of this code existed.

`tests/test_analyzer.py` opened the same way for #327 and this is the same shape one class
over: an expectation that cannot move with its subject. `command_survey.precondition` builds
ADR 0014's specimen in PyFiji and `command_survey.stack_digest` is the harness's own
`stackDigest`, so `test_swap_quadrants_reproduces_the_measured_cell` compares eight hex
characters against the committed row and nothing else. It agreed on the first run.

WHAT IS ASSERTED THAT NO CELL COULD SAY
=======================================

Three things, and each is a claim this module's header makes:

  * **The quadrant swap is an exact permutation** — swept over four pixel types and both
    parities of size, against a rule written out in the test rather than in the module, so
    the two cannot drift into each other. Odd sizes are the case ij1 says nothing about:
    `size = ip.getWidth()/2` is integer division and `run`'s only guard is `width==height`,
    so a 5x5 image keeps its middle row and column.
  * **`FFT Options...` refuses on the layout of its own dialog**, and its macro arm does
    not — which is the empty cell `tools/empty_cells.py` rules on, reproduced.
  * **`Image > Overlay > Add Selection...` reaches the same layout absence today**, on a row
    `overlay_commands` calls built. That is #288's row and not this ticket's to re-verdict,
    so it is asserted here rather than changed: the day somebody fixes either, this test says
    which.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (executer, fft, generic_dialog, image_processor,   # noqa: E402
                        macro, overlay_commands)
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32  # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "plugin" / "FFT.java").read_text(encoding="utf-8")
GD_JAVA = (IJ1 / "gui" / "GenericDialog.java").read_text(encoding="utf-8")
FHT_JAVA = (IJ1 / "process" / "FHT.java").read_text(encoding="utf-8")

#: `run`'s body alone, sliced rather than transcribed for `test_commands.RUN_BODY`'s reason:
#: an upgrade that moves an arm fails here instead of leaving a stale sentence behind.
RUN_BODY = JAVA.split("public void run(String arg) {")[1].split(
    "\t/**\n\t * Performs a forward FHT transform.")[0]

#: `swapQuadrants(ImageStack)`'s body, `:479-483` — the one place in the class where the
#: transform engine is named on a row that runs, and the name is dead.
STACK_SWAP_BODY = JAVA.split("void swapQuadrants(ImageStack stack) {")[1].split("\n\t}")[0]

#: `doForwardTransform`'s body, `:247-300`.
FORWARD_BODY = JAVA.split("void doForwardTransform(FHT fht) {")[1].split(
    "\tprivate void setImageProperties")[0]

#: `pad`'s body, `:332-356`.
PAD_BODY = JAVA.split("ImageProcessor pad(ImageProcessor ip) {")[1].split("\n\t}")[0]

ROWS = {r["label"]: r for r in cs.effects()}

#: The five backlog paths #324 owns, off the issue body's own marker. Written out rather than
#: re-derived so that a row silently leaving the menu is a failure here too.
OWNED_PATHS = (
    "Process > FFT > FFT",
    "Process > FFT > FFT Options...",
    "Process > FFT > Inverse FFT",
    "Process > FFT > Redisplay Power Spectrum",
    "Process > FFT > Swap Quadrants",
)

#: The error `IJ.error(title, msg)` writes into `IJ.logs`, and the reference's `log=` term for
#: two of the five rows: `log=FFT: Frequency domain image required \n `.
NO_FREQUENCY_DOMAIN = "<<error>> FFT: Frequency domain image required"


def crude(text):
    """7 px per character. `test_new_image.py`'s stand-in, for its reason: `layout()` needs a
    measurer before `show_dialog` reaches the listener, and not one assertion here is a
    coordinate. The refusal this file asserts is measurer-independent — every column is 0 px
    wide whatever the font — and `test_the_refusal_does_not_depend_on_the_measurer` is the
    assertion that says so."""
    return 7 * len(text)


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this class's seven statics and the macro table.

    `fft.reset()` is the one that matters and it is not ij1's: `Do forward transform` is a
    static a dialog writes, so a test that ticked it would hand the next test a class that
    transforms on `FFT Options...`. The thread name goes back too — `macro.get_options` gates
    on it (`Macro.java:86-95`) and a leaked `Run$_` name makes a *later* file's dialog test
    take the macro fork.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    fft.reset()
    generic_dialog.measurer = None


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns the front `ImagePlus`.

    `tests/test_clipboard.py`'s fixture, less the letter: every assertion here reads the image
    rather than the pre-state string.
    """
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    return WindowManager.current_image


def two_slice_stack(labels):
    """An 8x8 two-slice stack, with `labels` or with none.

    `run`'s `:81` reaches `doComplexInverseTransform` for **any** two-slice image, so the
    subject of those three tests is the stack size and the first label and nothing else —
    which is why they build their own image rather than reshaping a specimen.
    """
    from pyfiji.ij1.image_plus import ImagePlus

    imp = ImagePlus.from_array("two", np.arange(2 * 8 * 8, dtype=np.uint8).reshape(2, 8, 8))
    imp.slice_labels = labels
    assert imp.stack_size() == 2
    return imp


def cell(label, key, specimen="a"):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    after = ROWS[label][f"after_{specimen}"]
    for part in after.split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


# ===========================================================================
# 1. The five rows, and the split
# ===========================================================================

def test_this_class_owns_all_five_rows_and_none_answers_notbuilt():
    """The ticket at the level the survey can see it, counted off the live registry.

    ~~Three run, two refuse by a mechanism the survey recognises~~ -- **all five run**, and
    none is left `NotBuilt` or `an unbuilt arm`, which is
    `.claude/ralph/destination_check.py`'s discharge rule spelled out where a reader of this
    file can see it. #352 moved `FFT` by building the Hartley transform;
    [#502](https://github.com/aseeber/PyFiji/issues/502) moved `FFT Options...` by measuring
    that nothing had ever stopped it -- `_refuse("options")` had no caller and the layout its
    sentence named is never asked on the arm the reference took.

    The `MENU_GAPS` loop below is kept and reads an absent table as empty, because a module
    with no refusals is the state this one is now in and a loop deleted cannot notice one
    coming back.
    """
    gaps = getattr(fft, "MENU_GAPS", {})
    assert set(fft.MENU_ROWS) | set(gaps) == {
        "FFT", "FFT Options...", "Inverse FFT", "Redisplay Power Spectrum",
        "Swap Quadrants"}
    assert len(OWNED_PATHS) == 5
    for label in fft.MENU_ROWS:
        factory, argument = executer.COMMANDS[label]
        assert factory is fft.FFT
        assert argument == fft.MENU_ROWS[label]
        assert executer.is_built(factory, label), label
    for label in gaps:
        factory, sentence = executer.COMMANDS[label]
        assert factory.__name__ == "NeedsMechanism", label
        assert sentence == gaps[label]
        assert not executer.is_built(factory, label), label


def test_every_row_takes_its_argument_from_the_props_file():
    """`IJ_Props.txt`'s `fft01`-`fft04` and `fft09`, read off the vendored copy rather than
    trusted from the module. `fft05` is a separator and `fft06`-`fft08`/`fft10` are four other
    classes, which is why this class's five keys are not contiguous."""
    props = (pathlib.Path(fft.__file__).parent / "IJ_Props.txt").read_text(encoding="utf-8")
    declared = dict(re.findall(r'^fft\d+="([^"]+)",ij\.plugin\.FFT\("(\w+)"\)$',
                               props, re.M))
    assert declared == {"FFT": "fft", "Inverse FFT": "inverse",
                        "Redisplay Power Spectrum": "redisplay",
                        "FFT Options...": "options", "Swap Quadrants": "swap"}
    assert dict(fft.MENU_ROWS) == {k: v for k, v in declared.items()
                                   if k not in getattr(fft, "MENU_GAPS", {})}


# ===========================================================================
# 2. The three rows that run, against the cells a running Fiji recorded
# ===========================================================================

def test_the_precondition_is_the_reference_pre_state(staged):
    """Before asserting the swap, assert the *starting point* — otherwise a matching `after`
    digest could be two errors cancelling. `obs_a` writes it as the left half of
    `img.px=d3ad2131>4f892ae8`."""
    assert cs.stack_digest(staged) == "d3ad2131"
    assert ROWS["Swap Quadrants"]["obs_a"].split("img.px=")[1].split(">")[0] == "d3ad2131"
    assert (staged.width, staged.height, staged.stack_size()) == (64, 64, 17)


def test_swap_quadrants_reproduces_the_measured_cell(staged):
    """`Process > FFT > Swap Quadrants` on specimen a — `img.px=4f892ae8`, over all 17 slices.

    The strongest assertion in this file and the reason the ticket bought no reference of its
    own: eight hex characters recorded off a running Fiji, recomputed here by the harness's
    own `stackDigest`, with nothing between them that could have moved to fit.
    """
    fft.FFT().run("swap")
    assert cs.stack_digest(staged) == cell("Swap Quadrants", "img.px", "a") == "4f892ae8"
    assert IJ.logs == [], "the row logs nothing on a square image"
    assert not macro.aborted()


def test_the_swap_moves_the_pixels_and_nothing_else(staged):
    """`obs_a` is `img.px=d3ad2131>4f892ae8` and **that is its only term**, so the selection,
    the overlay and the threshold all survive the row.

    Worth asserting rather than inferring: ij1's `swapQuadrants` calls `ip.setRoi` four times
    and `ip.resetRoi()` once, on the *processor*, and a transcription that reached for
    `ImagePlus.roi` instead would clear the selection and still get the pixels right. ADR 0007
    gave `Plane` no ROI, so there is nothing to reset — and this is what says the two are
    different questions.
    """
    before = (staged.roi.bounds_rect(), staged.overlay, staged.title)
    fft.FFT().run("swap")
    assert (staged.roi.bounds_rect(), staged.overlay, staged.title) == before
    assert staged.roi.bounds_rect() == (32, 32, 16, 16)
    assert ROWS["Swap Quadrants"]["obs_a"] == "img.px=d3ad2131>4f892ae8"


@pytest.mark.parametrize("staged", ["b"], indirect=True)
def test_swap_quadrants_on_the_oblong_specimen_is_the_measured_error(staged):
    """Specimen b is 96x64, so `:69`'s `imp.getWidth()==imp.getHeight()` is false and `:73`'s
    titled `IJ.error` runs. The cell: `log=Swap Quadrants: Image must be square`,
    `threw=Macro canceled`, and `img.px=95e1f19c` — unmoved.

    **The abort is a flag here and a throw there**, which is `macro.abort`'s own ruling: no
    PyFiji thread can end `Macro$`, so what the reference recorded as `threw` is `aborted()`
    on this side. The log line and the unmoved digest are the same on both.
    """
    before = cs.stack_digest(staged)
    fft.FFT().run("swap")
    assert IJ.logs == ["<<error>> Swap Quadrants: Image must be square"]
    assert macro.aborted(), "a titled IJ.error aborts (IJ.java:843,852-853)"
    assert cs.stack_digest(staged) == before == cell("Swap Quadrants", "img.px", "b")
    assert before == "95e1f19c"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
@pytest.mark.parametrize("row,argument", [("Inverse FFT", "inverse"),
                                          ("Redisplay Power Spectrum", "redisplay")])
def test_the_two_frequency_domain_rows_are_the_measured_error(staged, row, argument):
    """Both rows on both specimens: `THREW`, with `log=FFT: Frequency domain image required`.

    Four cells and one line of ij1 twice over — `:92` for `Inverse FFT` and `:453` for
    `Redisplay Power Spectrum`, which is the same message from two methods. That both rows are
    `invariant` in the reference is the reason all four cells are the same, and asserting the
    pair on both specimens is what makes that tier a reading rather than a label.
    """
    before = cs.stack_digest(staged)
    fft.FFT().run(argument)
    assert IJ.logs == [NO_FREQUENCY_DOMAIN]
    assert macro.aborted()
    assert cs.stack_digest(staged) == before, "neither row touches a pixel"
    assert ROWS[row]["outcome"] == "THREW"
    assert ROWS[row]["tier"] == "invariant"
    for specimen in ("a", "b"):
        assert "FFT: Frequency domain image required" in ROWS[row][f"obs_{specimen}"]


def test_the_fht_property_is_null_because_one_line_of_ij1_writes_it(staged):
    """`imp.getProperty("FHT")` is what both of those rows stop on, and the claim that it can
    only ever answer null is checkable against ij1's own text: `setProperty("FHT", ..)` occurs
    **once** in the whole class, at the tail of `doForwardTransform`.

    So the null test is not a stub standing in for an unbuilt branch — it is the state every
    image PyFiji can produce is in, and the branch behind it is unreachable until the engine
    lands. `docs/wayfinder/the-claim-and-the-row.md` is about the opposite mistake.
    """
    assert JAVA.count('setProperty("FHT"') == 1
    assert 'imp2.setProperty("FHT", fht);' in FORWARD_BODY
    assert staged.get_property("FHT") is None


# ===========================================================================
# 3. The swap as arithmetic — what no cell can say
# ===========================================================================

def plane_of(size, image_type):
    """A deterministic plane of `size` x `size`, one per pixel type this can hold."""
    dtype = {GRAY8: np.uint8, COLOR_256: np.uint8, GRAY16: np.uint16,
             GRAY32: np.float32, COLOR_RGB: np.uint32}[image_type]
    values = np.arange(size * size, dtype=np.int64).reshape(size, size)
    if image_type in (GRAY8, COLOR_256):
        values = values % 256
    elif image_type == COLOR_RGB:
        values = 0xFF000000 | (values * 7919) & 0xFFFFFF
    return image_processor.Plane(pixels=values.astype(dtype), image_type=image_type)


def expected_swap(pixels):
    """The permutation, written out here rather than imported — `size = w//2`, quadrant 1 with
    3 and 2 with 4, and everything from index `2*size` on left alone.

    Deliberately not `fft.swap_quadrants`' own arithmetic reshaped: two spellings of one rule
    is how a test stops being able to fail.
    """
    n = pixels.shape[0]
    size = n // 2
    out = pixels.copy()
    out[size:2 * size, 0:size] = pixels[0:size, size:2 * size]
    out[0:size, size:2 * size] = pixels[size:2 * size, 0:size]
    out[size:2 * size, size:2 * size] = pixels[0:size, 0:size]
    out[0:size, 0:size] = pixels[size:2 * size, size:2 * size]
    return out


@pytest.mark.parametrize("image_type", [GRAY8, GRAY16, GRAY32, COLOR_RGB])
@pytest.mark.parametrize("size", [1, 2, 3, 4, 5, 6, 7, 8, 16])
def test_the_swap_is_the_exact_quadrant_permutation(size, image_type):
    """36 cells: four pixel types by nine sizes, even and odd.

    All four go through `image_processor.crop` and `insert`, and `insert` is
    `copyBits(.., COPY)` — which for an 8-bit destination runs `convertToByte(true)` on its
    source (`ByteProcessor.java:497`). Same type on both sides, so the coercion is the
    identity; asserting it over four types is what says so rather than assuming it.
    """
    plane = plane_of(size, image_type)
    want = expected_swap(plane.pixels)
    fft.swap_quadrants(plane)
    assert np.array_equal(plane.pixels, want)


@pytest.mark.parametrize("size", [3, 5, 7])
def test_an_odd_width_keeps_its_middle_row_and_column(size):
    """`size = ip.getWidth()/2` is Java integer division and `run`'s only guard is
    `width==height` (`:69`), so an odd square is a legal `Swap Quadrants` subject and the
    outer `2*(w//2)` square is all that moves.

    Nothing in ij1 says this and the arithmetic is the only place it is written down, which is
    why it is swept rather than argued. The last row and column are asserted *equal* to the
    input — the one direction a permutation bug would not show up in the digest above, because
    specimen a is 64 wide and never takes this arm.
    """
    plane = plane_of(size, GRAY16)
    before = plane.pixels.copy()
    fft.swap_quadrants(plane)
    edge = 2 * (size // 2)
    assert np.array_equal(plane.pixels[edge:, :], before[edge:, :])
    assert np.array_equal(plane.pixels[:, edge:], before[:, edge:])
    assert not np.array_equal(plane.pixels[:edge, :edge], before[:edge, :edge])


def test_a_one_pixel_image_is_unchanged_rather_than_an_error():
    """`size` is 0, so all four `setRoi` rectangles are `0x0` and all four inserts are
    no-ops. `image_processor.crop`'s docstring says a `0x0` rectangle gives a `0x0` plane
    rather than an error, and this is the row that depends on it."""
    plane = plane_of(1, GRAY8)
    fft.swap_quadrants(plane)
    assert plane.pixels.tolist() == [[0]]


def test_the_stack_arm_swaps_every_slice_and_not_the_shown_one(staged):
    """`:481`'s loop is `1..stack.size()`, so `Swap Quadrants` on a 17-slice stack moves 17
    planes. The digest above would catch a loop that stopped early; this catches the opposite
    error a digest cannot distinguish — a loop that ran on the wrong plane each time — by
    asserting each slice against the permutation of *its own* pixels.
    """
    before = [staged.plane(*staged.position_from_index(n)).copy()
              for n in range(1, staged.stack_size() + 1)]
    fft.FFT().run("swap")
    for n, was in enumerate(before, start=1):
        now = staged.plane(*staged.position_from_index(n))
        assert np.array_equal(now, expected_swap(was)), n


def test_the_stack_arm_omits_a_line_that_would_have_refused_the_row():
    """`swapQuadrants(ImageStack)`'s first statement is `new FHT(new FloatProcessor(1, 1))` and
    `fht` is never read again (`:480`).

    A transcription that took it literally would raise `NotTranscribed` out of a row the
    reference measured as `OK`, so `fft.swap_quadrants_stack` omits it — and this is the
    citation for the omission, asserted against ij1's own text in both directions: the
    constructor is there, and the variable it binds appears nowhere else in the method.

    It is harmless in ij1, which is the other half of the argument: `FHT(ImageProcessor)` is a
    `FloatProcessor` copy and a `resetRoi` with no power-of-two check in it at all —
    `powerOf2Size` is a separate method nothing on this path calls.
    """
    assert "new FHT(new FloatProcessor(1, 1))" in STACK_SWAP_BODY
    assert STACK_SWAP_BODY.count("fht") == 1, "bound once, read never"
    constructor = FHT_JAVA.split(
        "public FHT(ImageProcessor ip, boolean isFrequencyDomain) {")[1].split("\n\t}")[0]
    assert "powerOf2Size" not in constructor
    assert "resetRoi();" in constructor


# ===========================================================================
# 4. `FFT Options...` — the row the ticket's `silent` column mispriced
# ===========================================================================

def test_the_dialog_is_seven_spanning_widgets_and_no_labelled_field():
    """Why the row refuses, stated as a property of the dialog rather than of the error text.

    ij1 gives a checkbox `gridwidth = 2` (`GenericDialog.java:558`) and a message the same, and
    only a label/field pair makes a single-column cell. `showDialog` builds one message and six
    checkboxes and calls no `addNumericField`, `addStringField` or `addChoice` — so both
    columns are 0 px wide and `arrange_grid` refuses on the first spanning cell it reaches.
    """
    show_dialog = JAVA.split("void showDialog() {")[1].split("\n\t}")[0]
    assert show_dialog.count("gd.addCheckbox") == 6
    assert show_dialog.count("gd.addMessage") == 1
    for absent in ("addNumericField", "addStringField", "addChoice", "addSlider"):
        assert absent not in show_dialog, absent
    add_checkbox = GD_JAVA.split(
        "private void addCheckbox(String label, boolean defaultValue, boolean isPreview) {"
    )[1].split("\n\t}")[0]
    assert "c.gridwidth = 2;" in add_checkbox


def test_the_interactive_arm_refuses_on_the_column_growth_pass(staged):
    """A click. `generic_dialog.show_dialog` adds the buttons, lays out, and raises.

    ~~The row's `MENU_GAPS` sentence and this raise are the same absence said twice~~ --
    since [#502](https://github.com/aseeber/PyFiji/issues/502) there is no `MENU_GAPS`
    sentence and the raise is the only place this absence is said, which is the correction
    rather than a loss: the raise is in `generic_dialog.arrange_grid`, which is where the
    absence *is*, and the row is one that runs on the arm it is graded by.

    So this asserts the asymmetry rather than the agreement -- a click raises, and the
    vocabulary carries no name for it, because no row waits on it.
    """
    generic_dialog.measurer = lambda: crude
    generic_dialog.show_listener = lambda gd: None
    with pytest.raises(NotTranscribed, match="column-growth"):
        fft.FFT().run("options")
    assert "FFT Options..." not in getattr(fft, "MENU_GAPS", {})
    assert "GridBagLayout's column-growth pass" not in {
        name for name, _pattern in cs.MECHANISM_NAMES}


def test_the_refusal_does_not_depend_on_the_measurer(staged):
    """A measurer that returns 0 for everything still leaves the insets, and the insets are
    enough: `setInsets(0, 20, 0)` before the message is a 20 px left inset against a 0 px
    column. So the refusal is a property of the dialog's *shape* and not of its font, which is
    what makes the claim above safe to make without a measured geometry."""
    generic_dialog.measurer = lambda: (lambda text: 0)
    generic_dialog.show_listener = lambda gd: None
    with pytest.raises(NotTranscribed, match="column-growth"):
        fft.FFT().run("options")


def test_the_macro_arm_runs_and_reproduces_the_empty_cell(staged):
    """The arm the reference took, and the reason `FFT Options...`' cell is empty rather than
    absent: `GenericDialog.show_dialog` returns at `:1509-1512` under macro options, before it
    lays anything out, so every `getNextBoolean` reads false off the options string, `iDoFFT`
    is false at `:516` and `run` returns at `:56` having transformed nothing.

    `tools/empty_cells.py`'s ruling for this row said exactly that before this module existed.
    Asserted here against the row's own cell: the reference's `after` and `obs` columns are
    both `-`, and the digest does not move.
    """
    threading.current_thread().name = "Run$_test_fft"
    macro.set_options("nothing=here")
    before = cs.stack_digest(staged)
    subject = fft.FFT()
    subject.run("options")
    assert subject.i_do_fft is False
    assert cs.stack_digest(staged) == before
    assert IJ.logs == []
    assert ROWS["FFT Options..."]["outcome"] == "OK"
    assert ROWS["FFT Options..."]["after_a"] == ROWS["FFT Options..."]["obs_a"] == "-"
    assert ROWS["FFT Options..."]["after_b"] == ROWS["FFT Options..."]["obs_b"] == "-"


def test_the_row_runs_through_the_registry_and_not_only_the_class(staged):
    """#150's landing rule, and the door this row could not go through until #502.

    The test above drives `fft.FFT().run("options")`, which is the *class*. What a user
    clicks is `executer.run("FFT Options...")`, and while the label sat in `MENU_GAPS` that
    door raised `NeedsMechanism` before the class was ever asked — so the one assertion that
    could have separated *the row refuses* from *the registry refuses it* was the one nobody
    could make.

    Driven with the options string `tools/command_effects.js` uses verbatim
    (`command_effects.js:517`), because the fork at `FFT.java:486-492` reads `IJ.isMacro()`
    and the dialog reads `Macro.getOptions()` — two different predicates, which the test
    below this one is about, and an options string invented here could satisfy one and not
    the other.
    """
    executer.register_menu_rows()
    factory, argument = executer.COMMANDS["FFT Options..."]
    assert factory is fft.FFT and argument == "options"
    threading.current_thread().name = "Run$_test_fft"
    macro.set_options("path=x.tif", threading.current_thread())
    before = cs.stack_digest(staged)
    try:
        executer.run("FFT Options...")
    finally:
        macro.set_options(None, threading.current_thread())
    assert cs.stack_digest(staged) == before, "the cell is `-` and so is this"
    assert IJ.logs == []
    assert macro.aborted() is False


def test_the_measured_arm_leaves_every_static_false_including_the_one_that_starts_true(staged):
    """**The fork's guard is `IJ.isMacro()`, and `Macro.setOptions` does not set it.**

    `IJ.isMacro` is `macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`), so
    the reference's own arm took the *interactive* fork of `:486-492` and `:517-523` while
    `GenericDialog` took the *macro* fork of its own reads. The consequence is
    [#222](https://github.com/aseeber/PyFiji/issues/222)'s shape and it is observable: all five
    statics come back false, `displayFFT` included, which starts **true**. So one scripted
    click leaves that session unable to show a `FFT of...` window at all.

    `reuseWindow` is the sixth and is written at `:515` outside the guard, so it moves on
    either fork.
    """
    assert fft.DISPLAY_FFT is True, "the class default, FFT.java:29"
    threading.current_thread().name = "Run$_test_fft"
    macro.set_options("nothing=here")
    fft.FFT().run("options")
    assert (fft.DISPLAY_FFT, fft.DISPLAY_RAW_PS, fft.DISPLAY_FHT,
            fft.DISPLAY_COMPLEX, fft.DO_FFT, fft.REUSE_WINDOW) == (False,) * 6
    assert IJ.is_macro() is False, "the guard the fork reads, on the arm that was measured"


def test_reset_puts_the_seven_statics_back():
    """Not ij1's, and asserted because every other test in this file relies on it —
    `new_plugin.reset`'s precedent. Seven names: the six the dialog writes and `fileName`,
    which only the refused arm writes and so is `None` until the engine lands."""
    fft.DISPLAY_RAW_PS = fft.DISPLAY_FHT = fft.DISPLAY_COMPLEX = True
    fft.DISPLAY_FFT = False
    fft.DO_FFT = fft.REUSE_WINDOW = True
    fft.FILE_NAME = "s.tif"
    fft.reset()
    assert (fft.DISPLAY_RAW_PS, fft.DISPLAY_FHT, fft.DISPLAY_COMPLEX) == (False,) * 3
    assert fft.DISPLAY_FFT is True
    assert (fft.DO_FFT, fft.REUSE_WINDOW, fft.FILE_NAME) == (False, False, None)
    assert 'fileName = imp.getTitle();' in RUN_BODY, "the one writer, FFT.java:107"


# ===========================================================================
# 5. `FFT` — the one row the engine gates, and what stands behind it
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_forward_row_runs_and_its_digest_is_the_cell_a_running_fiji_recorded(staged):
    """`Process > FFT > FFT` — **built by [#352](https://github.com/aseeber/PyFiji/issues/352),
    and this file's only assertion on a pixel ij1 itself produced.**

    Until #352 this row was `MENU_GAPS`' first entry, naming `ij.process.FHT`. The engine
    landed and the row runs, and what grades it is not a reading: `command-effects.tsv:316`
    carries `img.px` for a 16×16 8-bit `FFT of s.tif` on **both** specimens — `132896f8` from
    an 8-bit 64×64 stack and `76962490` from a 16-bit 96×64 one — recomputed here by the
    harness's own `stackDigest` over `ij1/fht.py`'s transform, its log scaling and its
    quadrant swap.

    The two specimens are not a repetition. Both preconditions carry `roi=32,32,16,16`, so
    `run:99-100` crops to the selection and `pad` takes its early return in each; what differs
    is the pixel type the FHT's constructor converts from, and a transform that agreed with
    one and not the other would be a `convertToFloat` bug rather than an arithmetic one.
    """
    which = staged.title and "a" if staged.bit_depth() == 8 else "b"
    fft.FFT().run("fft")
    out = WindowManager.get_image_by_title("FFT of s.tif")
    assert out is not None, "the row opens one window and this is it"
    assert (out.width, out.height, out.bit_depth(), out.stack_size()) == (16, 16, 8, 1)
    assert cs.stack_digest(out) == cell("FFT", "img.px", which)
    assert cs.stack_digest(out) in ("132896f8", "76962490")
    assert IJ.logs == [], "the row logs nothing"
    assert not macro.aborted()


def test_the_forward_arm_reached_the_statistics_engine_and_that_stopped_being_a_gap():
    """**The queue's promise held for this row, and for the wrong reason.**

    #324 filed `FFT` under `ij.process.FHT` and said out loud that landing the engine would
    *not* turn the row green, because two reads of `ij.process.ImageStatistics` stand behind
    the transform — `pad`'s `getStatistics(ip, MEAN, null)` for a padded border's fill value,
    and `doForwardTransform`'s `ps.getStats().mean` two statements after the window is shown.
    Both citations are still exactly true of ij1's text and are asserted here.

    What was false by the time #352 arrived is the conclusion. `ij1/image_statistics.py` had
    been built by #327 and #329 in between, and `get_statistics` fills the mean whatever the
    option word asks for — so when the engine landed the arm had no absent *mechanism* left,
    only untranscribed lines, and the row was built in the same commit. The prediction held;
    its stated cause did not. `docs/wayfinder/fft-invariant-rows.md` §6.
    """
    assert "ImageStatistics.getStatistics(ip, MEAN, null)" in PAD_BODY
    assert "fht.powerSpectrumMean = ps.getStats().mean;" in FORWARD_BODY
    assert "forward" not in fft.NOT_TRANSCRIBED, (
        "the sentence that named the engine went with the row it refused for")
    assert "FFT" not in getattr(fft, "MENU_GAPS", {}) and "FFT" in fft.BUILT_LABELS
    assert not any(name == "ij.process.ImageStatistics"
                   for name, _pattern in cs.MECHANISM_NAMES), (
        "a name with no row refusing on it first is dead vocabulary -- "
        "command_survey.MECHANISM_NAMES' own rule, and this one never had a row")
    assert not any(name == "ij.process.FHT" for name, _pattern in cs.MECHANISM_NAMES), (
        "and the engine's own entry left the table by that same rule when its one row ran")


def test_inverse_ffts_two_special_cases_refuse_before_the_general_one(staged):
    """`:76-85`. `Inverse FFT` tests the *title* and then the stack size before it looks at the
    property, so both branches are reachable from a click on an ordinary image — one titled
    `FHT of ...` and one two slices deep.

    Neither is a hypothetical: `doForwardTransform:263` is what writes that title, and a
    two-slice stack is what `File > Import > Image Sequence...` gives a folder of two.

    **The sentence moved in #352 and the branch did not.** It named `ij.process.FHT` until the
    engine landed; what stops the arm now is `FFT.unpad`, one call further on.
    """
    staged.set_title("FHT of s.tif")
    with pytest.raises(NotTranscribed, match="FFT.unpad"):
        fft.FFT().run("inverse")
    assert "if (imp.getTitle().startsWith(\"FHT of\")) {" in RUN_BODY


def test_a_two_slice_stack_labelled_real_refuses_where_ij1_transforms(staged):
    """The other branch, `:81-83` into `doComplexInverseTransform`.

    Reached only when the first slice's label is exactly `Real` (`:540-541`), which is what
    `doForwardTransform`'s complex output writes. `c2c2DFFT` then builds an `FHT` of its own
    (`:577`), so the branch refuses on the same name.
    """
    subject = fft.FFT()
    subject.imp = two_slice_stack(("Real", "Imaginary"))
    with pytest.raises(NotTranscribed, match="ij.process.FHT"):
        subject.do_complex_inverse_transform()


def test_an_unlabelled_two_slice_stack_throws_where_ij1_throws(staged):
    """**ij1's own null dereference, reproduced on purpose.**

    `:540` is `stack.getSliceLabel(1).equals("Real")` — the label is the *receiver*, and
    `ImageStack.getSliceLabel` returns null for a slice nothing labelled. So opening two images
    as a stack and clicking `Inverse FFT` throws `NullPointerException` in Fiji before the
    guard it looks like can return. `new_image.py`'s ruling is that an `AttributeError` stands
    in for one, and `!=` on `None` would not raise — so the comparison is spelled to.
    """
    subject = fft.FFT()
    subject.imp = two_slice_stack(None)
    assert subject.imp.slice_label(1) is None
    with pytest.raises(AttributeError, match="FFT.java:540"):
        subject.do_complex_inverse_transform()
    assert 'if (!stack.getSliceLabel(1).equals("Real"))' in JAVA


def test_a_two_slice_stack_labelled_anything_else_returns_silently():
    """`:540-541`'s own guard, on the arm it was written for: a two-slice stack whose first
    label is *not* `Real` returns with nothing done and nothing logged. Asserted so that the
    two branches above are read as branches rather than as one refusal — `run` reaches this
    method for any two-slice image, and most of them are not a complex transform's output."""
    subject = fft.FFT()
    subject.imp = two_slice_stack(("Left", "Right"))
    assert subject.do_complex_inverse_transform() is None
    assert IJ.logs == []


def test_redisplays_unbuilt_half_is_named_in_prose_and_carries_no_raise():
    """`:454-455` is `fht.getPowerSpectrum()` and `imp.setProcessor(null, ps)`, and this module
    puts **no** `NotTranscribed` there — the one place it declines to write a refusal down.

    The reason is that the two lines are provably unreachable rather than merely unreached: the
    null test above them can only be true, because `setProperty("FHT", ..)` has one writer in
    the whole of ij1 and it is inside this class's own refusal. A `_refuse` call would be a
    line doing nothing while its sentence claims a mechanism — `CONTEXT.md`'s twelfth caution
    — so the absence is named in the method's docstring instead.

    Asserted in both directions, because this is an *omission* and an omission with no test is
    indistinguishable from an oversight: no `redisplay` key in `NOT_TRANSCRIBED`, and the
    docstring that stands in for it still says what it is standing in for.
    """
    assert "redisplay" not in fft.NOT_TRANSCRIBED
    # Whitespace-collapsed: the sentence wraps across lines in the source and a reflow is not
    # a change of claim.
    doc = " ".join(fft.FFT.redisplay_power_spectrum.__doc__.split())
    assert "getPowerSpectrum" in doc and "twelfth caution" in doc
    assert 'ImageProcessor ps = fht.getPowerSpectrum();' in JAVA


# ===========================================================================
# 6. The claim this ticket falsified, and the row that owns it
# ===========================================================================

def test_add_selections_no_selection_dialog_reaches_the_same_absence():
    """**`arrange_grid`'s docstring said *"nothing measured reaches that"* and it was false.**

    `overlay_commands._remove_existing_dialog` is one message and one checkbox on an arm whose
    own docstring says *"The row is still built"*, and it needs 279 px where its columns give
    0 — the same refusal `FFT Options...` gets, from a row the survey reports as running.

    That row is [#288](https://github.com/aseeber/PyFiji/issues/288)'s and #324 does not
    re-verdict it. This test is what makes the finding survive the ticket: it fails the day
    somebody fixes either half, and says which. The struck sentence stays in
    `generic_dialog.arrange_grid` with #324 beside it, and the corrected paragraph naming both
    rows is asserted here too — a correction with no oracle is the next stale sentence.

    **The count in that paragraph moved from two to three with
    [#325](https://github.com/aseeber/PyFiji/issues/325)**, and this test is where it was
    caught: `Edit ▸ Options ▸ Plots...` reaches the same refusal with five labelled
    fields in its dialog, so the *cause* this paragraph gives — no single-column cell, both
    columns 0 px wide — turned out to be sufficient and not necessary. The two rows named
    here are still the two that reach it that way, which is why the assertion below is on
    the header and on both spellings rather than on the number alone.

    **Three to four with [#302](https://github.com/aseeber/PyFiji/issues/302)**, and the
    fourth is what the paragraph's *other* generality had left: `Edit ▸ Options ▸ Roi
    Defaults...` overflows by **one pixel** on ij1's own advances where the two rows before
    it overflowed by 90 and 34. So *"the overflowing cell moves with the font and the verdict
    does not"* now covers a dialog that in ij1 is barely wider than its columns, and the
    paragraph says so. Same assertion shape, one numeral on.

    **Four to five with [#308](https://github.com/aseeber/PyFiji/issues/308)**, and the fifth
    is what the paragraph's *first* generality had left: `File ▸ Page Setup...` refuses under
    ij1's advances and under the crude measurer and **lays out under the zero one**. So
    *"the verdict does not depend on the measurer"* is no longer true of this raise as a whole,
    and the docstring says which four it is true of. The assertion below gains the fifth
    spelling for the same reason it holds four already: a row leaving this list silently is the
    failure mode, and the header's numeral is the only thing that counts them.

    **Five to six with [#317](https://github.com/aseeber/PyFiji/issues/317)**, and the sixth
    puts the first generality back where #308 had qualified it:
    `Image ▸ Hyperstacks ▸ Reduce Dimensionality...` overflows on its **insets** at 34 px
    against 0 under the zero measurer, so it refuses under all three and joins the four this
    docstring says *"the verdict does not depend on the measurer"* is true of. It is also the
    first of the six whose class is transcribed whole behind the refusal — no widget and no
    engine is missing, only this pass — which is what makes it the cheapest of them to turn
    green. Same assertion shape, one numeral on.
    """
    generic_dialog.measurer = lambda: crude
    generic_dialog.show_listener = lambda gd: None
    with pytest.raises(NotTranscribed, match="column-growth"):
        overlay_commands._remove_existing_dialog(None)
    assert "Add Selection..." in overlay_commands.BUILT_LABELS
    doc = " ".join(generic_dialog.arrange_grid.__doc__.split())
    assert "Six rows reach it" in doc, (
        "#317 added Image > Hyperstacks > Reduce Dimensionality... -- see this test's "
        "docstring")
    assert "roi_defaults_dialog" in doc and "printer.page_setup_dialog" in doc
    assert "hyper_stack_reducer.HyperStackReducer.show_dialog" in doc, (
        "the sixth spelling, for the reason the fifth was added: a row leaving this list "
        "silently is the failure mode and the header's numeral is the only thing that "
        "counts them")
    assert "_remove_existing_dialog" in doc and "show_dialog" in doc
    assert "sufficient and it is not necessary" in doc
    assert '(~~*"Nothing measured reaches that' in doc, (
        "the struck claim, kept rather than deleted -- docs/wayfinder/the-drifting-"
        "citation.md's rule")


# ===========================================================================
# 7. The inverse transform & doMasking (B4-5)
# ===========================================================================

def _oracle_g8():
    from pyfiji.ij1.image_plus import ImagePlus
    y, x = np.mgrid[0:16, 0:16]
    arr = ((x * 13 + y * 29 + (x * y) % 17) % 256).astype(np.uint8)
    return ImagePlus.from_array("g8.tif", arr)


def _forward_and_open(imp):
    WindowManager.set_temp_current_image(imp)
    try:
        fft.FFT().run("fft")
    finally:
        WindowManager.set_temp_current_image(None)
    return WindowManager.get_image_by_title("FFT of " + imp.title)


def test_inverse_fft_roundtrip_8bit_matches_ij1_oracle(staged):
    """Unmasked `Inverse FFT` on a 16x16 8-bit spectrum recovers pixels with maxDiff=0."""
    fft_imp = _forward_and_open(_oracle_g8())
    assert fft_imp is not None
    assert (fft_imp.width, fft_imp.height) == (16, 16)
    WindowManager.set_temp_current_image(fft_imp)
    try:
        fft.FFT().run("inverse")
    finally:
        WindowManager.set_temp_current_image(None)
    inv = WindowManager.get_image_by_title("Inverse FFT of g8.tif")
    assert inv is not None
    assert inv.bit_depth() == 8
    assert (inv.width, inv.height) == (16, 16)
    src = _oracle_g8().processor().pixels
    got = inv.processor().pixels
    assert int(np.max(np.abs(got.astype(np.int32) - src.astype(np.int32)))) == 0
    assert got.ravel()[:4].tolist() == [0, 13, 26, 39]


def test_inverse_fft_black_mask_filters_and_matches_ij1_oracle(staged):
    """Setting 0 (black) pixels in the spectrum enters filter mode via `doMasking`."""
    fft_imp = _forward_and_open(_oracle_g8())
    px = fft_imp.processor().pixels
    px[6:10, 6:10] = 0
    WindowManager.set_temp_current_image(fft_imp)
    try:
        fft.FFT().run("inverse")
    finally:
        WindowManager.set_temp_current_image(None)
    inv = WindowManager.get_image_by_title("Inverse FFT of g8.tif")
    assert inv is not None
    assert inv.processor().pixels.ravel()[:16].tolist() == [
        0, 0, 0, 0, 0, 0, 0, 8, 20, 27, 30, 32, 34, 38, 52, 81
    ]


def test_inverse_fft_white_mask_passes_and_matches_ij1_oracle(staged):
    """Setting 255 (white) pixels in the spectrum enters pass mode (`histogram[255]!=0`)."""
    fft_imp = _forward_and_open(_oracle_g8())
    px = fft_imp.processor().pixels
    px[6:10, 6:10] = 255
    WindowManager.set_temp_current_image(fft_imp)
    try:
        fft.FFT().run("inverse")
    finally:
        WindowManager.set_temp_current_image(None)
    inv = WindowManager.get_image_by_title("Inverse FFT of g8.tif")
    assert inv is not None
    assert inv.processor().pixels.ravel()[:16].tolist() == [
        93, 81, 84, 94, 99, 97, 89, 83, 84, 90, 100, 111, 122, 131, 130, 114
    ]


def test_inverse_fft_padded_16bit_non_square_matches_ij1_oracle(staged):
    """Non-square 12x10 16-bit input pads to 16x16 on forward and crops/converts back."""
    from pyfiji.ij1.image_plus import ImagePlus
    y, x = np.mgrid[0:10, 0:12]
    arr = ((y * 700 + x * 400) % 65535).astype(np.uint16)
    src = ImagePlus.from_array("g16.tif", arr)
    fft_imp = _forward_and_open(src)
    assert (fft_imp.width, fft_imp.height) == (16, 16)
    WindowManager.set_temp_current_image(fft_imp)
    try:
        fft.FFT().run("inverse")
    finally:
        WindowManager.set_temp_current_image(None)
    inv = WindowManager.get_image_by_title("Inverse FFT of g16.tif")
    assert inv is not None
    assert (inv.width, inv.height, inv.bit_depth()) == (12, 10, 16)
    assert inv.processor().pixels.ravel()[:16].tolist() == [
        0, 400, 800, 1200, 1600, 2000, 2400, 2800,
        3200, 3600, 4000, 4400, 700, 1100, 1500, 1900,
    ]


def test_inverse_fft_non_binary_edited_mask_logs_show_message(staged, capsys):
    """Editing mask pixels without hitting 0 or 255 triggers `IJ.showMessage` and leaves FHT unmasked."""
    fft_imp = _forward_and_open(_oracle_g8())
    px = fft_imp.processor().pixels
    px[8, 8] = 128
    px[px == 0] = 1
    px[px == 255] = 254
    capsys.readouterr()
    WindowManager.set_temp_current_image(fft_imp)
    try:
        fft.FFT().run("inverse")
    finally:
        WindowManager.set_temp_current_image(None)
    captured = capsys.readouterr().out
    assert "No pixels have been set to 0 (black) or" in captured


def test_inverse_fft_rgb_original_still_refuses_on_brightness_setter(staged):
    """An FHT whose `original_bit_depth` is 24 still refuses on `ColorProcessor.setBrightness`."""
    from pyfiji.ij1 import fht as fht_module
    fft_imp = _forward_and_open(_oracle_g8())
    fht_obj = fft_imp.get_property("FHT")
    fht_obj.original_bit_depth = 24
    fht_obj.rgb = object()
    WindowManager.set_temp_current_image(fft_imp)
    try:
        with pytest.raises(NotTranscribed, match="setBrightness"):
            fft.FFT().run("inverse")
    finally:
        WindowManager.set_temp_current_image(None)
