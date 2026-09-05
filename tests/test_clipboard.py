"""Six rows, two clipboards, and the one that refuses is the one that never leaves the process — #304.

`ij.plugin.Clipboard` looks like a ticket whose hard rows are the two that cross to the
operating system, and [#211](https://github.com/aseeber/PyFiji/issues/211) had already ruled
both of those before this ticket started. What is left unbuildable is `Edit > Paste`, whose
clicked arm is a *floating* selection — and the reason a reading of `Clipboard.java` cannot see
that is that the fork is one ordinary Java call below it, in `ImagePlus.paste`.

WHAT THIS FILE ASSERTS AND WHERE EACH ASSERTION'S EVIDENCE COMES FROM
====================================================================
Four different kinds, and they are kept apart on purpose because they are not equally strong:

* **The committed cells**, for `Copy`, `Cut` and `Internal Clipboard` — whole-cell comparisons
  on both specimens through `command_survey.precondition` and `observable`, which is the
  ordinary treatment and the strongest thing here.
* **#156's two predicted digests**, for `Copy to System`. `3cbc0a77` and `ef51ed10` were
  derived from ij1's source before either was measured, and `ef51ed10` is a committed cell.
  Reproducing them *through this module* rather than through a probe is what turns a prediction
  into a derivation, and it is #188's `the after-value` discharge for the row.
* **A clipboard the test sets itself**, for `System Clipboard`. Its committed cell is not an
  assertion target in either half — its input is the operator's desktop, ADR 0014's #211
  addendum — so the three arms are driven against a board the test wrote.
* **ij1's source**, for the arms no cell reaches: the non-identity half of `Copy`'s empty cell,
  the `spaste` dead end, and the two arms that refuse.

THE SELF-SWEEP TRAP, AND WHY IT CANNOT FIRE HERE
================================================
Every Java citation in this file is a real one that resolves, so `tools/line_citations.py` and
`tools/range_citations.py` read them as claims and are meant to. The fixtures that could have
been a problem are the mechanism sentences: `clipboard.MENU_GAPS`' value is compared against
`executer.MECHANISM_GAPS` by identity rather than retyped, and the refusal messages are matched
on a fragment rather than quoted whole. Nothing here spells a citation that is not one.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import clipboard_fidelity as cf                                  # noqa: E402
import command_survey as cs                                      # noqa: E402
from pyfiji.ij1 import clipboard, executer, image_plus, image_processor, roi as roi_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

ROWS = {r["label"]: r for r in cs.effects()}

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")

#: The class's own source, when the pinned tree is unpacked. Three tests read it and each one
#: skips rather than passing quietly when it is not — `build/` is gitignored, and a test that
#: silently stopped comparing would be the shape `tools/check_sweep.py`'s `DECLINES` exists for.
JAVA = ((IJ1 / "plugin" / "Clipboard.java").read_text(encoding="utf-8")
        if (IJ1 / "plugin" / "Clipboard.java").exists() else None)

#: `ImagePlus.java`, for the one assertion that is about a *callee* rather than about this class.
IMAGE_PLUS_JAVA = ((IJ1 / "ImagePlus.java").read_text(encoding="utf-8")
                   if (IJ1 / "ImagePlus.java").exists() else None)

needs_tree = pytest.mark.skipif(JAVA is None, reason="build/ij1src is not unpacked")

#: The five rows a click runs and the one that refuses. Not trusted — the split is re-derived
#: from the inventory below, so this is the expectation and not the evidence.
BUILT = ("Copy", "Cut", "Copy to System", "Internal Clipboard", "System Clipboard")
GAPPED = "Paste"


class Board:
    """A system clipboard in a dict, which is the whole of the test harness for two rows.

    **The operator's clipboard is never touched**, which is
    [#156](https://github.com/aseeber/PyFiji/issues/156)'s refusal of a harness that writes it
    and [#178](https://github.com/aseeber/PyFiji/issues/178)'s rule about a channel PyFiji does
    not own. `ui/clipboard.py` is the real one and no test installs it.

    `state` is exactly what `ij1/clipboard.system_clipboard`'s protocol says `contents()`
    returns, so a test sets the clipboard by assigning the answer it wants the row to read.
    """

    def __init__(self, state=None):
        self.state = state
        self.published = []

    def publish(self, rgb):
        self.published.append(None if rgb is None else np.array(rgb, copy=True))
        self.state = None if rgb is None else ("image", self.published[-1])

    def contents(self):
        return self.state


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this module's one global.

    `clipboard.system_clipboard` is process-wide and every test that drives a crossing row sets
    it, so a leak would let one test's board answer the next test's read — and `contents()`
    returning a stale image is exactly the state `File > New > System Clipboard` reports as
    success.
    """
    saved = clipboard.system_clipboard
    yield
    clipboard.system_clipboard = saved


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns `(letter, directory)`.

    `command_survey.precondition` now ends with `imp.copy(False)`, so the internal clipboard is
    filled before any test runs — which is the reference's own `reset()` and is why `Copy`'s
    cell is empty rather than absent.
    """
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    return which, directory


def _board(state=None):
    board = Board(state)
    clipboard.system_clipboard = board
    return board


# ---------------------------------------------------------------------------
# 1. The six rows are one module's, and the split is five and one
# ---------------------------------------------------------------------------

def test_this_class_owns_all_six_rows_and_none_answers_notbuilt():
    """The ticket at the level the survey can see it, counted off the inventory.

    Before #304 all six answered `NotBuilt` — *"ij1 answers this row with
    `ij.plugin.Clipboard`"* — which was true and is now a lie about five of them and the wrong
    promise about the sixth: `Edit > Paste` is not waiting for a ticket to transcribe the class,
    it is waiting for a mechanism underneath it.

    Counted off `command-inventory.tsv` rather than off `MENU_ROWS`, so the class's own
    declaration cannot be the thing that decides how many rows it has.
    """
    inventory = [r for r in cs.read_tsv("command-inventory.tsv")
                 if r["klass"] == "ij.plugin.Clipboard"]
    assert len(inventory) == 6, sorted(r["path"] for r in inventory)
    assert {r["label"] for r in inventory} == set(BUILT) | {GAPPED}

    declared = set(clipboard.MENU_ROWS) | set(clipboard.MENU_GAPS)
    assert declared == {r["label"] for r in inventory}
    assert set(clipboard.MENU_ROWS) == set(BUILT)
    assert set(clipboard.MENU_GAPS) == {GAPPED}
    # `BUILT_LABELS` equals `MENU_ROWS` because the refusing row is a `MENU_GAPS` entry and
    # never enters `MENU_ROWS` — `gel_analyzer`'s rule, and the reason this class adds nothing
    # to `test_menus.UNBUILT_ARMS`.
    assert set(clipboard.BUILT_LABELS) == set(clipboard.MENU_ROWS)


def test_every_row_is_registered_to_this_module_and_paste_to_a_mechanism():
    """The registry, which is what a click actually reaches.

    Five reach `clipboard.Clipboard` and one reaches `executer.NeedsMechanism`, and the
    mechanism sentence is the module's own object rather than a copy of it — a retyped string
    would go on passing after the module's changed.
    """
    owners = executer._register_command_modules()
    for label in (*BUILT, GAPPED):
        assert owners[label] == "pyfiji.ij1.clipboard", label
    for label in BUILT:
        factory, _arg = executer.COMMANDS[label]
        assert factory is clipboard.Clipboard, label
    factory, arg = executer.COMMANDS[GAPPED]
    assert factory is executer.NeedsMechanism
    assert executer.MECHANISM_GAPS[GAPPED] is clipboard.MENU_GAPS[GAPPED]


def test_the_paste_gap_names_a_mechanism_the_survey_declares():
    """A refusal whose sentence matches no `MECHANISM_NAMES` pattern turns the survey pane red.

    Asserted here as well as there because the two fail for different readers, and because this
    is the entry's *own* ticket: `a floating paste selection` was added to that vocabulary by
    #304 and `mechanism_reach.SITES` gained the three `Roi` methods behind it in the same
    commit. A name in one and not the other is the pair #290 found and is checked by
    `tools/mechanism_reach.py --check`.
    """
    sentence = clipboard.MENU_GAPS[GAPPED]
    assert cs.mechanism_named(sentence) == "a floating paste selection"
    assert "a floating paste selection" in dict(cs.MECHANISM_NAMES)
    import mechanism_reach

    assert "a floating paste selection" in mechanism_reach.SITES


def test_clicking_paste_refuses_and_says_what_it_is_waiting_for():
    """The row, driven. `NeedsMechanism` phrases the value as *"PyFiji has no {arg} yet"*."""
    with pytest.raises(NotTranscribed, match="floating paste selection"):
        executer.run(GAPPED)


# ---------------------------------------------------------------------------
# 2. The ladder, against ij1's — including the arm ij1 writes and never reads
# ---------------------------------------------------------------------------

@needs_tree
def test_the_ladder_answers_five_of_ij1s_six_arms_and_names_the_sixth():
    """`Clipboard.run`'s dispatch against this module's, argument for argument.

    The six ij1 tests are the six menu arguments; PyFiji builds five and `paste` is answered
    before `run` is reached, so its absence here is the registration's doing rather than a
    missing branch. `run`'s terminal raise names it, which is `commands.py`'s rule: an argument
    with no branch raises rather than pretending.
    """
    import re

    # **Sliced at the alt rewrite on both sides, and the first draft of this test was not.**
    # `arg.equals("copy")` and `arg.equals("paste")` appear *twice* in `run` — once in the
    # rewrite block (`:22-25`) and once in the ladder (`:27-30`) — so a regex over the whole
    # method finds the same six either way and cannot see the asymmetry the test below is
    # about. The port has the same shape for the same reason: it transcribes the block.
    ladder = JAVA.split('arg = "spaste";')[1]
    ij1_arms = set(re.findall(r'arg\.equals\("([a-z]+)"\)', ladder))
    assert ij1_arms == {"copy", "paste", "cut", "scopy", "showsys", "show"}

    port = pathlib.Path(clipboard.__file__).read_text(encoding="utf-8")
    ours = set(re.findall(r'arg == "([a-z]+)"', port.split('arg = "spaste"')[1]))
    assert ours == ij1_arms - {"paste"}

    with pytest.raises(NotTranscribed, match="'paste' refuses at the row"):
        clipboard.Clipboard().run("paste")


@needs_tree
def test_alt_paste_is_ij1s_own_dead_end_and_the_ladder_has_no_arm_for_it():
    """**`spaste` is written by `:24-25` and read by nothing**, so alt+Paste does nothing in ij1.

    The rewrite block tests two arguments and assigns two others; the ladder below it tests six,
    and `scopy` is in both while `spaste` is in neither. That asymmetry is a defect in ij1 and
    is transcribed rather than tidied, so the day PyFiji has real modifiers it inherits the
    behaviour rather than a corrected version of it.

    Read off the source rather than asserted from the port, because the claim is about ij1.
    `IJ.alt_key_down()` is false for every PyFiji gesture, so neither rewrite fires today and
    the port's own copy of the block is unreachable — which is why the *source* is the evidence.
    """
    import re

    assigned = set(re.findall(r'arg = "([a-z]+)"', JAVA))
    tested = set(re.findall(r'arg\.equals\("([a-z]+)"\)', JAVA))
    assert assigned == {"scopy", "spaste"}
    assert "scopy" in tested, "alt+Copy reaches an arm"
    assert "spaste" not in tested, "and alt+Paste reaches none: ij1's own dead end"

    port = pathlib.Path(clipboard.__file__).read_text(encoding="utf-8")
    assert 'arg = "spaste"' in port, "transcribed, dead end and all"
    assert not IJ.alt_key_down(), "so neither rewrite can fire here"


# ---------------------------------------------------------------------------
# 3. The three internal rows, against their committed cells
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_cut_reproduces_both_of_fijis_cells(staged):
    """One key on each specimen and it is `img.px` — the ROI's rectangle cleared to black.

    **The cell is one key and reproducing it takes four separate rules**, which is why it is
    worth more than its width suggests: the crop that goes to the clipboard, the background
    colour's *index* on the specimen's LUT, that index mapped back through the display range,
    and the fill's rectangle. `test_the_background_colour_is_zero_on_both_specimens_for_two
    _different_reasons` is where the middle two are separated.

    `clip` does **not** move and is asserted so: the precondition already left the identical
    crop there, so `Cut`'s copy half rebuilds a byte-identical clipboard. That is the same
    reasoning `empty-cells.tsv` gives for `Copy`'s cell being empty, and here it is the control
    that says this row's one moved key really is the only one.
    """
    which, _ = staged
    cell = ROWS["Cut"]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys == ["img.px"], "the whole of this row's observable"
    before = cs.snapshot()["clip"]
    executer.run("Cut")
    assert cs.observable(keys) == cell
    assert cs.snapshot()["clip"] == before, "the copy half rebuilds an identical clipboard"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_copys_cell_is_empty_and_the_instrument_was_watching(staged):
    """An empty cell asserted over every key rather than over the empty string.

    `empty-cells.tsv:13` files this row as an *identity arm*: the reference's `reset()` ends
    with `imp.copy(false)` (`command_effects.js:2232`), so the slot already holds the crop this
    row is about to make and `ImagePlus.java:2910-2911` rebuilds a byte-identical one. Nothing
    moves — and *nothing moved while 29 keys were watched* is a claim where *nothing moved* is
    not, which is `test_simple_commands.py`'s treatment of its three empty cells.

    The non-identity arm is asserted separately below, off ij1's source, because no cell of the
    reference reaches it.
    """
    which, _ = staged
    assert ROWS["Copy"]["after_a" if which == "a" else "after_b"] == "-"
    before = cs.observable(sorted(cs.PRODUCED))
    executer.run("Copy")
    assert cs.observable(sorted(cs.PRODUCED)) == before


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_copys_other_arm_moves_the_clipboard_when_the_content_differs(staged):
    """`empty-cells.tsv:13`'s prescribed discharge: *"assert from source that a clipboard of
    different content moves `clip` (:2910-2913 has no guard)"*.

    The identity above is only evidence that *this* copy was a no-op. What makes the row's
    emptiness a property of the precondition rather than of the transcription is that moving the
    selection moves the digest, and there is no guard at `ImagePlus.java:2910-2913` that could
    have skipped the rebuild.
    """
    imp = WindowManager.current_image
    before = cs.snapshot()["clip"]
    imp.roi = Roi(x=0, y=0, width=16, height=16)
    executer.run("Copy")
    after = cs.snapshot()["clip"]
    assert after != before, "a different crop is a different clipboard"
    assert after.startswith("16x16:"), "and the same size, so only the content moved"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_internal_clipboard_reproduces_both_of_fijis_eighteen_key_cells(staged):
    """The fullest cell of the six, and the one that says the window shows the slot's own pixels.

    Eighteen keys on both specimens, and the load-bearing equality is inside them:
    `img.px` of the new window equals the digest half of the `clip` the precondition left. So
    `ip.duplicate()` (`Clipboard.java:179`) is asserted to be a copy of the clipboard rather
    than a re-crop of the source, which is the one way this row could have been built wrong and
    still produced a 16x16 window.
    """
    which, _ = staged
    cell = ROWS["Internal Clipboard"]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert len(keys) == 18, keys
    clip_digest = cs.snapshot()["clip"].split(":")[-1]
    executer.run("Internal Clipboard")
    assert cs.observable(keys) == cell
    assert cs.snapshot()["img.px"] == clip_digest, "the window shows the slot, not a re-crop"


def test_internal_clipboard_with_an_empty_slot_is_an_error_and_not_a_refusal():
    """`Clipboard.java:191-192` — `IJ.error("The internal clipboard is empty.")`.

    An `IJ.error` and not a `NotTranscribed`, because ij1's answer to an empty clipboard is a
    dialog rather than a shortfall. Driven with no precondition at all, which is the only state
    in which the slot is empty once `precondition` fills it.
    """
    image_plus.reset_clipboard()
    clipboard.show_internal_clipboard()
    assert IJ.last_error_message == "The internal clipboard is empty."


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_a_non_rectangular_clipboard_refuses_by_naming_the_filler(staged):
    """`Clipboard.java:182-188`'s arm, which neither specimen reaches.

    A clipboard whose ROI is an area but not a rectangle is shown with its surround cleared,
    through `IJ.run(imp2, "Clear Outside", null)` — `ij.plugin.filter.Filler`, a class PyFiji
    does not build. The precondition's selection is a rectangle, so the reference's two cells
    say nothing about this arm and a planted ROI is the only evidence there is for it.
    """
    imp = WindowManager.current_image
    imp.roi = Roi(x=32, y=32, width=16, height=16, type=roi_module.OVAL)
    executer.run("Copy")
    with pytest.raises(NotTranscribed, match="Filler"):
        executer.run("Internal Clipboard")


# ---------------------------------------------------------------------------
# 4. Copy to System — #156's predictions, derived through the transcription
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged,want", [("a", "3cbc0a77"), ("b", "ef51ed10")],
                         indirect=["staged"])
def test_copy_to_system_publishes_the_digest_156_predicted_from_source(staged, want):
    """**#188's `the after-value` discharge for this row, and #156's prediction, in one.**

    `docs/wayfinder/sampled-cells.tsv` rules this row *"assert the after-value ... and never the
    term"*, because the `sysclip` term's before side is the operator's desktop. The after-value
    is the published image, and its two digests were derived from ij1's source by #156 before
    either was measured (`tools/outside_jvm.py:86-88`). `ef51ed10` is a committed cell —
    `System Clipboard`'s `img.px` on both arms — so the b half is an absolute assertion against
    Fiji and the a half is the same model on the other specimen.

    **What makes this a derivation rather than a match** is that the digest is taken over what
    `Clipboard.copy_to_system` actually handed the board: the ROI's crop, the display range
    applied, the LUT resolved to RGB triples, alpha imposed, and `stack_digest`'s big-endian
    byte order. A model that agreed with the number by any other route would have to agree with
    it twice, on two specimens whose crops span 120 and about 10 grey levels.
    """
    board = _board()
    executer.run("Copy to System")
    assert len(board.published) == 1, "rendered once, at copy — #211's eagerness"
    published = board.published[0]
    assert published.shape == (16, 16)
    imp = ImagePlus.from_array("Clipboard", published, image_type=image_plus.COLOR_RGB)
    assert cs.stack_digest(imp) == want


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_the_read_equals_the_write_which_is_false_of_ij1(staged):
    """#211's one assertion about PyFiji that the original does not satisfy.

    In ij1 the reader and the writer can disagree: `getTransferData` renders lazily, so once the
    source `ImagePlus` is flushed an in-JVM read hands back an image flavour with no image —
    the reference measured 329 such readings in half a after `Copy to System` published a real
    digest. Under the eagerness ruling they cannot. The divergence is named `render-once` and
    `roi-at-copy` in `clipboard_fidelity.DIVERGENCES` rather than left to prose, and this is
    what it buys.

    The source image is closed between the write and the read, which is what `reset()` did to
    ij1 and is the state that produced those 329 readings.
    """
    board = _board()
    executer.run("Copy to System")
    published = board.published[0]
    WindowManager.current_image.close()
    kind, read_back = board.contents()
    assert kind == "image"
    assert np.array_equal(read_back, published), "the bytes outlived the image"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_a_visible_overlay_would_need_flatten_and_the_specimens_reach_it_empty(staged):
    """The arm that is taken on both specimens and changes nothing — and the one that refuses.

    `Clipboard.java:169`'s test is `getOverlay()!=null`, and `Overlay.crop` returns an *empty*
    overlay rather than null (`Overlay.java:226-234`), so the cropped image reaches that line
    with a non-null empty list and ij1 flattens with nothing to draw. This asserts the
    intersection really is empty rather than asserting the refusal did not happen, because the
    two would be indistinguishable from the row's outcome.

    An overlay ROI *inside* the crop takes the same arm with something to draw, and that is
    Java2D stroking — refused by name.
    """
    imp = WindowManager.current_image
    assert len(imp.overlay) == 1, "the precondition's own overlay, at 4,4,8,8"
    cropped = imp.crop()
    assert cropped.overlay is not None, "non-null, which is why ij1 flattens"
    assert len(cropped.overlay) == 0, "and empty, which is why flattening changes nothing"

    imp.set_overlay([Roi(x=34, y=34, width=4, height=4)])
    _board()
    with pytest.raises(NotTranscribed, match="flatten"):
        executer.run("Copy to System")


def test_copy_to_system_with_no_clipboard_installed_refuses_by_naming_the_seam():
    """`Clipboard.setup` (`:97-100`), which is a JDK call in ij1 and a seam here.

    The refusal names `ui/` rather than the JDK, because that is where a reader has to go: an
    application that never called `ui.clipboard.install` has no board, and the answer is to
    install one rather than to wait for a ticket.
    """
    clipboard.system_clipboard = None
    with pytest.raises(NotTranscribed, match="system clipboard"):
        clipboard.setup()


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_the_platforms_silence_is_transcribed_and_pyfijis_shortfall_is_not(staged):
    """`:105-107`'s `catch (Throwable t) {}`, and the one exception to it.

    ij1 swallows everything the platform throws while publishing, so a clipboard another
    process is holding open leaves `Edit > Copy to System` silent. That is transcribed. What is
    **not** swallowed is `NotTranscribed`: PyFiji's own shortfall reaching a `catch` written for
    somebody else's failure would file a gap as ij1's silence, which is
    `executer.Executer.run`'s re-raise rule one level down.
    """
    class Angry(Board):
        def publish(self, rgb):
            raise OSError("CloseClipboard failed")

    clipboard.system_clipboard = Angry()
    executer.run("Copy to System")                              # silent, as ij1 is

    class Unbuilt(Board):
        def publish(self, rgb):
            raise NotTranscribed("something PyFiji has not got")

    clipboard.system_clipboard = Unbuilt()
    with pytest.raises(NotTranscribed):
        executer.run("Copy to System")


# ---------------------------------------------------------------------------
# 5. System Clipboard — three arms against a clipboard the test set
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_system_clipboard_shows_an_image_it_published_itself(staged):
    """The arm the row exists for, and the round trip is the assertion.

    `Copy to System` writes and `System Clipboard` reads, both against the board this test owns,
    so the digest that comes out of the new window is the digest that went onto the clipboard.
    The window is RGB whatever the source was — `:128-133` paints into a `TYPE_INT_RGB` buffer —
    which is why specimen a's 8-bit crop comes back at `img.bd=24`.
    """
    board = _board()
    executer.run("Copy to System")
    published = ImagePlus.from_array("x", board.published[0],
                                     image_type=image_plus.COLOR_RGB)
    want = cs.stack_digest(published)

    executer.run("System Clipboard")
    assert cs.snapshot()["img.title"] == "Clipboard"
    assert cs.snapshot()["img.bd"] == "24", "TYPE_INT_RGB, whatever the source was"
    assert cs.snapshot()["img.lut"] == "direct"
    assert cs.snapshot()["img.px"] == want


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_an_offered_image_that_does_not_decode_is_ij1s_own_error(staged):
    """`Clipboard.java:121-124`, and the ticket's premise about it was false.

    #211's body argued that eagerness makes this branch unreachable, *"which is a refusal to
    transcribe a branch"*. It is reachable: a `QMimeData` can offer the image format and hand
    back bytes that are not an image, and #211 measured that. What eagerness closes is one
    *route* to the branch — ij1's own, where the program flushed the image its clipboard was
    still pointing at — and that is `no-self-null` in `clipboard_fidelity.DIVERGENCES`.

    The sentence is compared against `clipboard_fidelity.ERROR_MESSAGE` rather than retyped,
    because two spellings of one quoted string is how they drift.
    """
    _board(("image", None))
    executer.run("System Clipboard")
    assert IJ.last_error_message == clipboard.UNCONVERTIBLE
    assert clipboard.UNCONVERTIBLE == cf.ERROR_MESSAGE
    assert IJ.statuses[-1] == "", ":123 clears the status bar"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_neither_flavour_is_the_other_error(staged):
    """`:142-143` — the arm reached when the clipboard holds something that is not an image."""
    _board(None)
    executer.run("System Clipboard")
    assert IJ.last_error_message == clipboard.NO_IMAGE_ON_CLIPBOARD


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_a_text_clipboard_names_the_editor_and_the_row_is_still_built(staged):
    """**#211 left this decision to the build ticket in as many words, and this is it.**

    *"`Clipboard.java:134-141` opens an `Editor` for a text clipboard, and PyFiji has no script
    editor ... Whether `showsys` refuses through it or shows the text some other way is the
    build ticket's."* The ruling is: **refuse by naming the editor, and keep the row built.**

    The alternative was to put the whole row in `MENU_GAPS`, and it loses because it withdraws
    the image arms — which are the row's purpose, are fully buildable, and are what #211 spent a
    ticket ruling on. `gel_analyzer.BUILT_LABELS`' second rule is the precedent: two of its
    three built rows carry a refusal inside them.

    The sentence deliberately reuses the words `executer.LADDER_GAPS` uses for the same gap on
    140 other rows, so the survey reads one mechanism rather than two spellings of one — the
    same rule `script_gap` follows for `.ijm`.
    """
    _board(("text", "some text somebody copied"))
    with pytest.raises(NotTranscribed, match="text editor"):
        executer.run("System Clipboard")
    assert cs.mechanism_named(clipboard.show_system_clipboard.__doc__ or "") is None, (
        "the docstring is prose; the sentence is in the raise")


def test_the_reader_rows_committed_cell_is_not_an_assertion_target_and_the_table_says_so():
    """Read off `clipboard-fidelity.tsv` rather than restated — ADR 0014's #211 addendum.

    The reference recorded two *different arms* for this row: launch a's clipboard held text and
    launch b's held an image launch a had published. Neither is a reading of the specimens, so
    nothing above compares against the cell. Asserting that here, from the committed table,
    keeps the reason attached to the tests that would otherwise look thin.
    """
    rows = {r["label"]: r for r in cf.build()}
    assert "not a target in either half" in rows["System Clipboard"]["asserts"]
    assert rows["System Clipboard"]["pyfiji"] == "live read"
    assert rows["Copy to System"]["pyfiji"] == "eager write"
    assert rows["Copy to System"]["diverges"] == "render-once,roi-at-copy"


# ---------------------------------------------------------------------------
# 6. `setColor(Color)`, which `Edit > Cut` is the first caller of
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("which,want", [("a", 0), ("b", 0)])
def test_the_background_colour_is_zero_on_both_specimens_for_two_different_reasons(which,
                                                                                   want):
    """Both specimens fill with 0 and **the arms that decide it are not the same arm**.

    Specimen a is 8-bit: `ByteProcessor.setColor` is `getBestIndex(black)`, and the nearest
    entry to `(0,0,0)` on a grey ramp is index 0 (`ByteProcessor.java:324-327`).

    Specimen b is 16-bit with a display range of 60000..65535, and `ShortProcessor.setColor`'s
    general arm would map index 0 back through that range — `:999`'s
    `getMin() + (getMax()-getMin())*(bestIndex/255.0)`, which is **60000**. What gives 0 is the
    middle arm at `:993-997`: index 0, a display minimum above zero, and a colour whose RGB is
    exactly zero. Take that arm away and specimen b's `Cut` writes 60000 and its committed
    digest does not reproduce.

    Two agreeing answers from two different computations, which is #295's third published gap in
    miniature — and the reason this is asserted separately from the cell rather than through it.
    """
    from pyfiji.ij1 import toolbar

    arr, _labels, drange = cs.specimen_planes(which)
    plane = image_processor.Plane(arr[0], image_plus.GRAY8 if which == "a"
                                  else image_plus.GRAY16,
                                  *(drange or (None, None)))
    assert image_processor.best_index(plane, toolbar.BACKGROUND_COLOR) == 0
    assert int(image_processor.color_value(plane, toolbar.BACKGROUND_COLOR)) == want
    if which == "b":
        # The general arm, run directly, to show what the middle arm is worth.
        lo, hi = plane.range()
        assert int(lo + (hi - lo) * (0 / 255.0)) == 60000, "what :999 alone would give"


def test_the_weighting_branch_is_the_identity_until_a_preference_moves(monkeypatch):
    """**`ImageProcessor.java:273-278` scales by `3*w` and the default `w` is `1/3`.**

    So on the team's install the branch is the *identity*: `round(3 * 255 * (1/3)) == 255`, and
    a saturated red is compared unweighted. Measured rather than reasoned about, because the
    conclusion is surprising enough that a reading could go either way — the same query against
    an installed ramp palette, which skips the branch entirely, gives the same **85**.

    What makes the branch live is `Edit > Options > Conversions`' weighted checkbox
    (`color_processor.WEIGHTED_WEIGHTS`, `Prefs.java:562-564`). With it on, red is compared as
    `round(3*255*0.299) = 229` and the nearest grey moves 85 -> **76**. So a preference nothing
    in `ij.plugin.Clipboard` mentions can change what `Edit > Cut` fills a *coloured*-background
    selection with — which is the reason this is transcribed rather than collapsed to
    `getBestIndex` on the raw triple.

    Planted on both sides because neither toolbar colour on the team's install is coloured, and
    a defence nothing can exercise is one nobody can tell from a deletion (#233's rule).
    """
    from pyfiji.ij1 import color_processor

    plane = image_processor.Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8)
    assert image_processor.best_index(plane, (255, 0, 0)) == 85

    ramp = np.repeat(np.arange(256, dtype=np.uint8)[:, None], 3, axis=1)
    installed = image_processor.Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8,
                                      palette=ramp)
    assert image_processor.best_index(installed, (255, 0, 0)) == 85, (
        "the same answer with the branch skipped, which is what identity means")

    saved = color_processor.weighting_factors()
    monkeypatch.setattr(color_processor, "_weights",
                        list(color_processor.WEIGHTED_WEIGHTS))
    try:
        assert image_processor.best_index(plane, (255, 0, 0)) == 76
        assert image_processor.best_index(installed, (255, 0, 0)) == 85, (
            "and the installed palette is still unweighted, so the two now disagree")
    finally:
        color_processor.set_weighting_factors(*saved)


def test_setcolor_on_an_unset_range_refuses_rather_than_dropping_the_second_effect():
    """`ShortProcessor.java:990-992` also calls `setMinAndMax(0, 255)`.

    A function returning a value has nowhere to put that, so it refuses rather than returning
    the value and silently leaving the range alone. No PyFiji caller reaches it — every
    `ImagePlus` carries a range by the time a command draws on it — and the refusal is what
    keeps that claim checkable instead of assumed.
    """
    plane = image_processor.Plane(np.zeros((2, 2), np.uint16), image_plus.GRAY16)
    with pytest.raises(NotTranscribed, match="setMinAndMax"):
        image_processor.color_value(plane, (255, 255, 255))


# ---------------------------------------------------------------------------
# 7. The finding: two committed assets disagree about Edit > Paste
# ---------------------------------------------------------------------------

@needs_tree
def test_the_macro_fork_verdict_for_paste_is_contradicted_by_the_source():
    """**`macro-fork.tsv` records `Edit > Paste` as `no fork site` and there is one.**

    `docs/wayfinder/the-macro-fork.md:291` says the verdict *"is a positive claim that it
    reaches none"*, and for this row it is wrong. `macro_fork.reach`'s own docstring says it
    reads *"what one class's source says"*; `Clipboard.java` holds no `IJ.isMacro()`, and the
    fork is one ordinary Java call below it — `ImagePlus.paste` at `:2970`, deciding whether the
    row blits the clipboard in place or hands it to a floating selection.

    §7 of that document already knows the bound and rescues `Save As > Tiff...` from it with a
    second column, *"cheaper than widening the scan to every call between two ij1 classes"*.
    That rescue is per-family and there is none for `macro-running`; `Paste`'s cell is empty, so
    nothing in the reference could have contradicted the verdict either.

    **`docs/wayfinder/empty-cells.tsv:14` names both arms of that fork for this same row**, so
    the disagreement is between two committed assets and not between an asset and a reading. It
    is pinned rather than corrected: correcting it means widening `macro_fork`'s scan, which
    moves its verdict counts and is a different ticket. Whichever side moves first fails here.
    """
    forks = {r["label"]: r for r in cs.read_tsv("macro-fork.tsv")}
    assert forks["Paste"]["verdict"] == "no fork site", "the asset's claim"
    assert "IJ.isMacro()" not in JAVA, "and it is true of Clipboard.java"
    assert IMAGE_PLUS_JAVA is not None
    fork_line = IMAGE_PLUS_JAVA.splitlines()[2969]               # ImagePlus.java:2970
    assert "IJ.isMacro()" in fork_line, "but not of the method Clipboard.paste calls"

    empty = {r["label"]: r for r in cs.read_tsv("empty-cells.tsv")}
    assert "startPaste" in empty["Paste"]["discharge"], (
        "the other committed asset already knew both arms")


# ---------------------------------------------------------------------------
# 8. The class's own ruling table, and what it still does not rule
# ---------------------------------------------------------------------------

def test_every_row_of_the_fidelity_table_has_a_built_or_declared_counterpart():
    """`clipboard-fidelity.tsv`'s six against this module's six, joined on the argument.

    #211 wrote that table for this ticket and its `asserts` column is what the tests above are
    for; the join is asserted so that a row appearing in one and not the other is a finding
    rather than a test nobody wrote.
    """
    declared = dict(clipboard.MENU_ROWS)
    declared[GAPPED] = "paste"
    table = {r["label"]: r["arg"] for r in cf.build()}
    assert table == declared


def test_the_internal_clipboard_is_the_half_211_declined_to_rule():
    """`clipboard_fidelity`'s *WHAT THIS DOES NOT RULE* is still true, and now for one reason
    fewer.

    That section says the internal clipboard is not a fidelity question — *"an in-process buffer
    holding an `ImagePlus` is what ij1 has"* — and names `simple_commands.reset_clipboard` as
    refusing in its name. The refusal is gone as of #304 and the ruling is unchanged, which is
    the right outcome for a paragraph that said there was nothing to rule: building the thing
    did not create a decision.
    """
    assert "internal clipboard" in cf.BEHAVIOURS
    for arg in ("copy", "cut", "paste", "show"):
        assert cf.RULINGS[arg][0] == "internal clipboard"
        assert cf.RULINGS[arg][1] == (), "and none of the four diverges"
    import inspect

    from pyfiji.ij1 import simple_commands

    body = inspect.getsource(simple_commands.SimpleCommands.reset_clipboard)
    assert "raise NotTranscribed" not in body, "#304 paid it"
