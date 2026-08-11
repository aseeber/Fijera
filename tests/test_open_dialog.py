"""`File ▸ Open...` — the row that was on screen and silently did nothing.

#61, and it has two halves that are evidenced completely differently.

**The command** has a measured cell. `command-effects.tsv`'s line 9 is
`File ▸ Open...` at `ij.plugin.Commands("open")`, tier `invariant`, and it opens an 8×8
8-bit TIFF into a window — 21 keys on each specimen, asserted here byte for byte. It is
the only row in that 419-row reference whose job is to **ask a person**, and the reason a
sweep could measure it at all is `OpenDialog`'s macro arm: `path=` in the options
(`OpenDialog.java:41`) short-circuits the dialog entirely. So the cell measures the
*opening*, and it measures it exactly.

**The dialog** has no cell and cannot have one. What #61 measured instead is *which of
`OpenDialog`'s two arms Fiji shows*, through the click path, plus what Windows says the
resulting window is — `docs/wayfinder/open-dialog-{env,arm,win32}.tsv`, and §6 below
asserts all three tables against the code they justify.

WHY THE ARM IS THE TICKET AND NOT A DETAIL
==========================================
`Commands.java:23-27` forks, `OpenDialog.java:48-51` forks again, and `ImageJ.java:214`
overrides the preference both forks read — on Windows, with every conjunct of its own
condition satisfied on this desktop. A source reading therefore concludes **Swing**, and
Swing would be a whole surface to reproduce. Measured through `IJ.doCommand("Open...")`
— the identical `Executer(cmd, imp)` constructor `ImageJ.actionPerformed` uses — it is
the **native AWT** arm, and Windows agrees from the other side: class `#32770` with a
`SHELLDLL_DefView` child and twelve child window classes.

That is the difference between a ticket and a rewrite. A native shell dialog is what
Qt's own `QFileDialog.getOpenFileName` shows, because **neither toolkit is drawing it**.

WHAT IS ASSERTED HERE AND WHAT CANNOT BE
========================================
Every test below drives real code. What none of them can do is put the dialog on screen:
`ui/open_dialog.run_open` is substituted, for the reason `conftest.py` gives — a modal
file dialog waits for a person, so a test reaching it hangs rather than fails. **What
that substitution cannot witness** (the thirty-fifth caution, named at the installation
in `ui/open_dialog.py` and again in `picks` below): whether the shell dialog would have
appeared, and what it would have looked like. The first is covered by the measurement's
`arm` table — Fiji's own dialog, driven through the same fork PyFiji transcribes; the
second has **no reference pixel of any of the three kinds**, and §6 asserts that claim
rather than asserting around it.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import commands, executer, macro, open_dialog        # noqa: E402
from pyfiji.ij1 import opener, prefs                                 # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402
from pyfiji.ui import open_dialog as open_dialog_ui                  # noqa: E402

pytestmark = pytest.mark.usefixtures("open_dialog_state")

ROOT = pathlib.Path(__file__).resolve().parent.parent
LABEL = "Open..."
ARGUMENT = "open"

#: **Line 9** of `docs/wayfinder/command-effects.tsv` (line 1 is the header), read once.
#: The *label* is the key
#: rather than the row number, because a row number is a claim about a file that moves —
#: `CONTEXT.md`'s thirty-sixth caution, whose own first outing got three row numbers
#: wrong.
ROW = {r["label"]: r for r in cs.effects()}[LABEL]

#: `command_effects.js:1148-1153`, the third image every row's `path=` option points at:
#:
#:     var oi = new ByteProcessor(8, 8);
#:     for (var y = 0; y < 8; y++) for (var x = 0; x < 8; x++) oi.set(x, y, x * 8 + y);
#:
#: **Deliberately specimen-independent** in ij1's own words, so `File ▸ Open...` opening
#: it is the same operation on both passes. Reproducible here because it is arithmetic
#: rather than a file: the digest `img.px=39a3c4c7` in the reference is over these 64
#: values, so rebuilding them is what makes the cell comparable at all.
O_TIF_PIXELS = np.array([[x * 8 + y for x in range(8)] for y in range(8)], np.uint8)

#: `command_effects.js:245`. Not `path=` plus any path: the options string is checked
#: against **all 123 substrings** ij1's option parsers sniff for, and `o.tif` under a
#: plain directory trips none. See `measuring.md`'s note on `contains("use")`.
OPTIONS = "path={}"

#: The two refusals' **unique** citations. Not the method names: `j_open`'s message
#: mentions `Opener.openMultiple` on purpose — naming the arm Fiji would really take is the
#: useful half of it — so a `match="openMultiple"` passes on both, and a mutant that stopped
#: reading the preference altogether survived a sweep behind exactly that.
JOPEN_CITATION = "OpenDialog.java:94-102"
MULTIPLE_CITATION = "Opener.java:181-222"


@pytest.fixture
def open_dialog_state(sample_row_state):
    """`sample_row_state`, plus the three module globals this row moves.

    `open_dialog`'s four statics are **process-wide** because ij1's are `static`, and one
    of them is written by every successful open (`OpenDialog.java:54`). Leaving them
    behind would let this file decide `test_drag_and_drop.py`'s outcome, which is the
    cross-file pollution #56 met between `test_cache_samples` and `test_import_url` —
    fixed there by restoring on **both** sides, which is what this does.

    `show_listener` and `IJ`'s macro flag likewise: a listener left installed would give
    a later test a dialog it never asked for, and a flag left set would silently send a
    *different* fork down its scripted arm.
    """
    saved_listener = open_dialog.show_listener
    open_dialog.reset()
    IJ.set_macro_running(False)
    macro.reset()
    yield
    open_dialog.show_listener = saved_listener
    open_dialog.reset()
    IJ.set_macro_running(False)
    macro.reset()
    IJ.statuses.clear()


@pytest.fixture
def picks(monkeypatch):
    """Substitute `ui/open_dialog.run_open` and record what it was asked.

    **WHAT THIS SUBSTITUTION CANNOT WITNESS**, named here as well as at the installation
    (the thirty-fifth caution): no shell dialog appears, so nothing below says the window
    would have opened, been modal, been positioned, or looked like Fiji's. What it *does*
    witness is everything on both sides of that window — the fork that chose it, the
    title and directory it was handed, and `Opener.open`'s reading of what came back.
    Fiji's own dialog is measured separately, in `docs/wayfinder/open-dialog-arm.tsv`.

    Returns a dict with `calls` (one `(title, directory, file_name)` per invocation) and
    a settable `answer`, so a test can make the same code path cancel or succeed.
    """
    from pyfiji.ij1 import image_plus

    state: dict = {"calls": [], "answer": None, "shown": []}

    def stub(parent, title, directory, file_name):
        state["calls"].append((title, directory, file_name))
        answer = state["answer"]
        return answer(parent) if callable(answer) else answer

    # A second substitution, and a smaller one: `ImagePlus.show` refuses outright with no
    # listener, so a test that opens a file needs *something* there. This registers the
    # image and computes **no geometry** — less than `command_survey.precondition`'s
    # stand-in, which does the frame arithmetic. So a test using this one may assert that
    # an image opened and became current, and must not assert anything about a window's
    # position or size; the cell tests use `precondition`'s listener for that.
    #
    # `set_current_image` and not `add_image`, because that is the call ij1's
    # `ImageWindow` constructor reaches — `WindowManager.addWindow` -> `addImageWindow` ->
    # `setCurrentWindow` (`WindowManager.java:310-317`) — and the difference decides
    # `current_image`.
    def show(imp):
        state["shown"].append(imp)
        WindowManager.set_current_image(imp)

    monkeypatch.setattr(open_dialog_ui, "run_open", stub)
    monkeypatch.setattr(image_plus, "show_listener", show)
    open_dialog_ui.install(None)
    return state


def write_o_tif(directory) -> pathlib.Path:
    """`o.tif` where the reference's `<tmp>` redaction expects it.

    `precondition` maps its `directory` argument to `<tmp>`, and the cell says
    `img.fi=<tmp>/o.tif|-` — so the file has to be **in that directory** and not merely
    somewhere. A version of this that used a sibling tmp dir compared a redacted path
    against an unredacted one and failed on `img.fi` alone, which reads like a `FileInfo`
    bug and is a test-layout bug.

    Written here rather than through `cs._write_specimen`, which always emits a `Labels`
    entry: ij1 saved this one with `FileSaver.saveAsTiff` and a single unlabelled plane
    has no label list at all. Passing `[None]` to tifffile raises inside its metadata
    writer, and passing `[""]` would put an empty label where ij1 has none — a different
    `img.labels` digest for a reason invented by the test.
    """
    import tifffile

    path = pathlib.Path(directory) / "o.tif"
    tifffile.imwrite(str(path), O_TIF_PIXELS, imagej=True)
    return path


@pytest.fixture
def ran(request, tmp_path):
    """The precondition for one specimen, then the row — through the **macro** arm.

    `IJ.run(label, OPTIONS)` is what the sweep drove, and it is two things at once:
    `Macro.setOptions(options)` so `OpenDialog` finds a `path=`, and `macroRunning = true`
    so `Commands.java:24`'s second conjunct is false. `executer.run` supplies the second;
    the options are set here because PyFiji's `run` takes no options argument, which is a
    named divergence in `executer.run` and not a shortcut taken here.
    """
    which = request.param
    directory = tmp_path / which
    cs.precondition(which, directory)
    o_tif = write_o_tif(directory)
    macro.set_options(OPTIONS.format(o_tif))
    executer.run(LABEL)
    return which


# ---------------------------------------------------------------------------
# 1. The row, and both of its whole cells
# ---------------------------------------------------------------------------

def test_the_row_is_registered_and_no_longer_refuses():
    """`Menus.java:112` — `addPlugInItem(file, "Open...", "ij.plugin.Commands(\\"open\\")",
    KeyEvent.VK_O, false)`.

    Measured rather than read: Fiji's own command table maps this label to
    `ij.plugin.Commands("open")` and its shortcut table maps `O` to `Open...`
    (`docs/wayfinder/open-dialog-env.tsv`), so unlike `File ▸ Import`'s forty-one Fiji
    rows this one needs no Fiji special case.
    """
    factory, arg = executer.COMMANDS[LABEL]
    assert (factory, arg) == (commands.Commands, ARGUMENT)
    # Per label as of #141: `Commands` answers three, and `commands.BUILT_LABELS` names all
    # three. Passing the label is what makes this assertion about *this row*.
    assert cs.is_built(factory, LABEL)


@pytest.mark.parametrize("ran", ["a"], indirect=True)
def test_the_row_opens_an_8x8_eightbit_image(ran):
    """Criterion 3, read off the image rather than off the cell."""
    imp = WindowManager.current_image
    assert (imp.width, imp.height) == (8, 8)
    assert imp.bit_depth() == 8
    assert imp.stack_size() == 1
    assert imp.title == "o.tif"


@pytest.mark.parametrize("ran", ["a", "b"], indirect=True)
def test_the_whole_cell_matches_fijis_own(ran):
    """**The ticket's first half.** Every key of the reference's cell, in its own order.

    `after_a`/`after_b` and not `obs_a`/`obs_b`, for the reason ADR 0014 gives and
    `command_effects.js:104-115` records: a before-value belongs to the precondition, and
    the precondition differs between passes by construction. `File ▸ Open...` is in fact
    the row that *taught* the reference that distinction — its own comment names this row
    as one of the two that a full-diff comparison wrongly classified as
    specimen-dependent.

    `cs.observable` raises `Unmeasured` for a key it cannot produce rather than dropping
    it, so a cell that grows a key fails here instead of being quietly asserted n-1 of n.
    """
    cell = ROW["after_a" if ran == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert cs.observable(keys) == cell


def test_the_recorded_cells_are_identical_which_is_fijis_property_not_ours():
    """The tier, read off the reference and never derived from PyFiji.

    ADR 0014's argument: *"the observable is the same on both specimens"* is a property of
    PyFiji that an unbuilt row satisfies for free. Made about the two **recorded** cells
    it is the measurement that says this row is invariant.
    """
    assert ROW["tier"] == "invariant"
    assert ROW["after_a"] == ROW["after_b"]
    assert ROW["outcome_a"] == ROW["outcome_b"] == "OK"
    assert ROW["klass"] == "ij.plugin.Commands"
    assert ROW["arg"] == ARGUMENT


@pytest.mark.parametrize("ran", ["a"], indirect=True)
def test_the_cell_names_the_file_and_not_a_url(ran):
    """`img.fi=<tmp>/o.tif|-` — the one `img.fi` shape a *local* read produces.

    The trailing `-` is the URL half, and it is the branch #56 found is live on a URL
    read: `fi_string` tests the URL for null **or empty** on one field, so a reader that
    supplied a `FileInfo` with `url=""` prints `-` where `openJpegOrGifUsingURL`'s
    lazily-made one prints the URL. Asserted here because this row is the control for
    that finding: same serialiser, local file, empty URL.
    """
    fi = WindowManager.current_image.original_file_info()
    assert cs.fi_string(fi) == "<tmp>/o.tif|-"
    assert "img.fi=<tmp>/o.tif|-" in ROW["after_a"]


def test_the_cell_is_twentyone_keys_and_a_twentysecond_would_fail_here():
    """The count, so a cell that grows a key fails instead of being asserted 21 of 22.

    `cs.observable` refuses a key it cannot produce, which covers a *new* key; this
    covers a key the reference gains that the serialiser happens to know — the
    twenty-ninth caution's shape, an expectation that moves with its subject.
    """
    assert len(cs.cell_keys(ROW["after_a"])) == 21
    with pytest.raises(cs.Unmeasured, match="rt"):
        cs.observable(["nimg", "rt"])


# ---------------------------------------------------------------------------
# 2. Criterion 3's three formats, and criterion 4's refusal
# ---------------------------------------------------------------------------

def open_through_the_dialog(picks, path):
    """`File ▸ Open...` end to end, with the dialog answering `path`.

    Through `commands.Commands().run("open")` rather than `opener.open(path)`, so what is
    exercised is the whole chain a click takes: the fork, `Opener.open()`, `OpenDialog`,
    the Marshal hop, `Opener.open(String)`, `open_image` and `ImagePlus.show`. Calling the
    reader directly would test the reader, which #55 already does.
    """
    picks["answer"] = str(path)
    commands.Commands().run(ARGUMENT)
    return WindowManager.current_image


def test_a_tiff_opens_through_the_dialog(picks, tmp_path):
    """Criterion 3, first format — and the same bytes the measured cell uses."""
    imp = open_through_the_dialog(picks, write_o_tif(tmp_path))
    assert imp is not None
    assert (imp.width, imp.height, imp.bit_depth()) == (8, 8, 8)
    assert imp.title == "o.tif"
    assert np.array_equal(imp.plane(), O_TIF_PIXELS)
    assert picks["shown"] == [imp]


def test_a_pgm_opens_through_the_dialog(picks, tmp_path):
    """Criterion 3, second format. **A P5, and the dispatch is on the bytes.**

    `getFileType` reaches `PGM` by the two-byte magic and a following whitespace byte
    (`Opener.java:1366-1368`), never by the extension — so this file could be called
    anything. Written by hand because a PGM is four ASCII fields and a raster, which makes
    it the one specimen in this file with no provenance question at all.
    """
    imp = open_through_the_dialog(picks, _write_pgm(tmp_path))
    assert imp is not None
    assert (imp.width, imp.height, imp.bit_depth()) == (3, 2, 8)
    assert imp.title == "p.pgm"
    assert np.array_equal(imp.plane(),
                          np.array([[0, 128, 255], [10, 20, 30]], np.uint8))


def test_a_zipped_dicom_opens_through_the_dialog(picks, cached_sample):
    """Criterion 3, third format — real bytes, pinned by
    `docs/wayfinder/open-samples-digests.tsv`.

    `cardio.dcm.zip` and not `ct.dcm.zip`: opened rather than read by name, `ct.dcm.zip`
    holds a big-endian **TIFF** (`executer.OPEN_SAMPLES_GAPS`' own lesson), so it would
    have exercised `openTiff` under a DICOM-shaped name. This one holds `Cardio.dcm` with
    `DICM` at offset 128, so the chain is `getFileType` -> `ZIP` -> `open_zip` ->
    `ij1/dicom.py`.
    """
    imp = open_through_the_dialog(picks, cached_sample("Cardio (RGB DICOM)"))
    assert imp is not None
    assert imp.bit_depth() == 24                # an RGB DICOM
    assert imp.title == "Cardio.dcm"
    assert (imp.width, imp.height) == (1000, 1000)


@pytest.mark.parametrize("build,expected_title", [
    (lambda d: write_o_tif(d), "o.tif"),
    (lambda d: _write_pgm(d), "p.pgm"),
])
def test_the_dialog_door_and_the_command_line_door_produce_the_same_image(
        picks, tmp_path, build, expected_title):
    """Criterion 3's *"indistinguishable from the one `--open` produces today"*.

    The three tests above assert each format's own properties; this one asserts the thing
    the criterion actually asks — that the **two doors agree**. `python -m pyfiji --open
    <file>` reaches `opener.open_image` and shows the result; `File ▸ Open...` reaches the
    same reader through `Commands.run("open")` -> `Opener.open()` -> `OpenDialog` ->
    `Opener.open(path)`. Comparing properties one at a time could not have caught a
    difference nobody thought to check, so this compares **every key
    `command_survey.observable` can produce** for the image, from both doors.

    The zipped DICOM is left out on purpose: it is 1000×1000×3 and the comparison would
    dominate the suite's runtime for a third witness of the same seam.
    """
    from pyfiji.ij1 import image_plus

    target = build(tmp_path)

    # Door 1: the entry point's own route, which is what `--open` runs.
    direct = opener.open_image(target)
    direct.show()
    keys = [k for k, _ in cs.cell_keys(ROW["after_a"]) if k.startswith("img.")]
    through_the_entry_point = cs.observable(keys)
    WindowManager.reset()
    picks["shown"].clear()

    # Door 2: the dialog.
    opened = open_through_the_dialog(picks, target)
    assert opened is not None
    assert opened.title == expected_title
    assert cs.observable(keys) == through_the_entry_point
    assert image_plus.show_listener is not None      # both doors really went through show


def _write_pgm(directory) -> pathlib.Path:
    """The same P5 `test_a_pgm_opens_through_the_dialog` uses, as a builder."""
    path = pathlib.Path(directory) / "p.pgm"
    path.write_bytes(b"P5\n3 2\n255\n" + bytes([0, 128, 255, 10, 20, 30]))
    return path


def test_a_gif_refuses_by_name_rather_than_silently_doing_nothing(picks):
    """Criterion 4, and the refusal is `getFileType`'s `case GIF` (`Opener.java:355-356`).

    **The ticket expected this to be a JPEG** — *"a JPEG picked from the dialog is the
    likeliest thing a demo audience will try"* — and that premise is out of date: #57
    built the JPEG path, so a JPEG opens (below). What a demo *can* still hit is a GIF
    through this door, because `File ▸ Open...` is the one route that reaches
    `ij.plugin.GIF_Reader` where the two warm routes reach `openJpegOrGif` by ij1's own
    special case at `:536-537`. #56's finding, arriving where it matters.

    Asserted as **prevention** and not as wording (the thirty-sixth caution): no image, no
    window, nothing shown. The message is checked only for the class a reader would go
    looking for.
    """
    gif = ROOT / "docs" / "wayfinder" / "jdk-specimens" / "i-opaque.gif"
    assert gif.exists()
    picks["answer"] = str(gif)
    with pytest.raises(NotTranscribed) as excinfo:
        commands.Commands().run(ARGUMENT)
    assert WindowManager.current_image is None
    assert WindowManager.images == ()
    assert picks["shown"] == []
    assert "GIF_Reader" in str(excinfo.value)


def test_a_jpeg_does_open_which_the_ticket_did_not_expect(picks, cached_sample):
    """The other half of criterion 4: what a demo audience tries **works**.

    Recorded as an assertion rather than a note, because the ticket's own text predicts a
    refusal here and a reader who trusted it would go looking for a gap that has been
    closed since #57. `Clown` is one of the four real-colour JPEGs of `File ▸ Open
    Samples`, so its bytes are digest-pinned and its expected result is measured.
    """
    imp = open_through_the_dialog(picks, cached_sample("Clown"))
    assert imp is not None
    assert imp.bit_depth() == 24
    assert imp.title == "clown.jpg"


def test_an_unreadable_format_refuses_and_names_what_is_transcribed(picks, tmp_path):
    """A `.bmp` — a type `getFileType` recognises and `openImage` has no arm for.

    The message lists what *is* transcribed rather than only what is not, which is the
    difference between *"cannot open this"* and *"here is the door you want"*. Also
    prevention-asserted.
    """
    path = tmp_path / "x.bmp"
    path.write_bytes(b"BM" + b"\0" * 200)
    picks["answer"] = str(path)
    with pytest.raises(NotTranscribed) as excinfo:
        commands.Commands().run(ARGUMENT)
    assert WindowManager.images == ()
    assert picks["shown"] == []
    message = str(excinfo.value)
    assert "getFileType returned bmp" in message
    assert "tif" in message                     # what it *can* read


# ---------------------------------------------------------------------------
# 3. The fork — both conjuncts, both arms
# ---------------------------------------------------------------------------

def test_the_measured_arm_is_the_awt_one_and_the_swing_one_refuses_by_name(picks):
    """Criterion 5: the unbuilt arm of the fork refuses **by name**, with its ij1 lines.

    Asserted as *prevention* and not as wording (the thirty-sixth caution): the Swing arm
    opens no image, shows no window and leaves the dialog untouched. The message's own
    content is checked only for the two citations a reader would follow.
    """
    before = len(WindowManager.images)
    with pytest.raises(NotTranscribed) as excinfo:
        open_dialog.j_open("Open", None, None)
    assert len(WindowManager.images) == before
    assert WindowManager.current_image is None
    assert picks["calls"] == []
    assert "OpenDialog.java:94-102" in str(excinfo.value)
    assert "Prefs.useJFileChooser" in str(excinfo.value)

    with pytest.raises(NotTranscribed) as excinfo:
        open_dialog.open_multiple()
    assert len(WindowManager.images) == before
    assert picks["calls"] == []
    assert "Opener.java:181-222" in str(excinfo.value)


def test_the_two_refusals_need_their_citations_to_be_told_apart():
    """**The obvious discriminator does not discriminate**, and a mutant proved it.

    `j_open`'s message *mentions* `Opener.openMultiple`, because naming the arm Fiji would
    really have taken is the useful half of it. So `pytest.raises(..., match="openMultiple")`
    passes on **both** refusals — and a mutant that stopped reading the preference
    altogether, sending every call to the AWT arm past fork 1 and into `j_open` at fork 2,
    survived a sweep behind exactly that. The ij1 line citations are unique; they are what
    every test here matches on.
    """
    with pytest.raises(NotTranscribed) as jopen:
        open_dialog.j_open("Open", None, None)
    with pytest.raises(NotTranscribed) as multiple:
        open_dialog.open_multiple()
    assert "openMultiple" in str(jopen.value)          # the string that fooled the sweep
    assert "openMultiple" in str(multiple.value)
    assert JOPEN_CITATION in str(jopen.value)
    assert JOPEN_CITATION not in str(multiple.value)
    assert MULTIPLE_CITATION in str(multiple.value)
    assert MULTIPLE_CITATION not in str(jopen.value)


def test_the_stored_bit_is_clear_so_the_fork_takes_the_awt_arm(picks, tmp_path):
    """`Commands.java:24`'s **first** conjunct, driven both ways.

    One value says what happened; both say what the flag *does*. Forced true, the command
    reaches `openMultiple` and refuses; left as ij1's `Prefs.load` leaves it, it reaches
    the dialog. That is the boundary rather than a sample — the discipline
    `tools/dragdrop_rule.js` used on a comparison operator.
    """
    assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is False
    picks["answer"] = None                     # a cancel, so nothing opens either way
    commands.Commands().run(ARGUMENT)
    assert len(picks["calls"]) == 1

    prefs.set(prefs.OPTIONS, prefs.get(prefs.OPTIONS) | prefs.JFILE_CHOOSER_BIT.mask)
    assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is True
    with pytest.raises(NotTranscribed) as refused:
        commands.Commands().run(ARGUMENT)
    # The citation, not the method name — see JOPEN_CITATION. This is fork **1**, so it
    # must be `openMultiple`'s refusal and not `jOpen`'s.
    assert MULTIPLE_CITATION in str(refused.value)
    assert JOPEN_CITATION not in str(refused.value)
    assert len(picks["calls"]) == 1            # the AWT arm was not reached a second time


def test_macro_running_picks_which_unbuilt_arm_and_cannot_reach_the_awt_one(picks):
    """`Commands.java:24`'s **second** conjunct — and the first draft of this test had
    the consequence backwards, which is worth keeping as the finding.

    It is tempting to read `!IJ.macroRunning()` as *"a script gets the single-file
    dialog"*, and with the preference **false** that is what happens. With the preference
    **true** it is not, because there are **two** forks on one flag and only the first has
    a `macroRunning` conjunct:

        Commands.java:24    useJFileChooser && !macroRunning  ->  openMultiple
        OpenDialog.java:48  useJFileChooser                   ->  jOpen

    So a scripted call with the flag true takes `Opener.open()` past the first fork and
    straight into `jOpen` at the second. Both arms are Swing, both are unbuilt, and the
    conjunct decides only **which refusal you get**. The AWT arm is unreachable with the
    flag set, from either entry point — which is why the *measurement* of the flag, and
    not this conjunct, is what makes `File ▸ Open...` work on this install.
    """
    prefs.set(prefs.OPTIONS, prefs.get(prefs.OPTIONS) | prefs.JFILE_CHOOSER_BIT.mask)
    picks["answer"] = None

    IJ.set_macro_running(True)
    with pytest.raises(NotTranscribed) as at_fork_two:
        commands.Commands().run(ARGUMENT)      # past fork 1, refused at fork 2
    assert JOPEN_CITATION in str(at_fork_two.value)

    IJ.set_macro_running(False)
    with pytest.raises(NotTranscribed) as at_fork_one:
        commands.Commands().run(ARGUMENT)      # refused at fork 1
    assert MULTIPLE_CITATION in str(at_fork_one.value)

    # Neither reached the platform dialog, which is the thing the two refusals prevent.
    assert picks["calls"] == []
    assert WindowManager.images == ()


def test_executer_run_sets_the_flag_and_clears_it_even_when_a_command_raises():
    """`IJ.java:324-327`, plus the `finally` ij1 can do without.

    ij1's `macroRunning = false` at `:327` is not in a `finally`, and it does not need to
    be: `Executer.run` catches `Throwable` one level down. PyFiji's re-raises
    `NotTranscribed` through it, so without the `finally` **one unbuilt command would
    leave the flag set for every command after it** — and the symptom would be a
    different fork silently taking its scripted arm, which is the least debuggable class
    of failure this file has anything to do with.
    """
    seen = []

    class Probe:
        def run(self, arg):
            seen.append(IJ.macro_running())
            raise NotTranscribed("a probe")

    executer.register("Macro Flag Probe", Probe)
    try:
        assert IJ.macro_running() is False
        with pytest.raises(NotTranscribed):
            executer.run("Macro Flag Probe")
        assert seen == [True]
        assert IJ.macro_running() is False
    finally:
        del executer.COMMANDS["Macro Flag Probe"]


def test_do_command_does_not_set_the_flag_because_ij_doCommand_is_one_line(picks):
    """`IJ.doCommand` is `new Executer(command, null)` and nothing else (`:287-289`).

    So a **click** reads `macroRunning()` false where a script reads it true, which is
    the whole asymmetry. Driven through the real threaded entry point rather than
    asserted of it.
    """
    seen = []

    class Probe:
        def run(self, arg):
            seen.append(IJ.macro_running())

    executer.register("Thread Flag Probe", Probe)
    try:
        executer.do_command("Thread Flag Probe").join(5)
        assert seen == [False]
    finally:
        del executer.COMMANDS["Thread Flag Probe"]


# ---------------------------------------------------------------------------
# 4. The dialog: what it is handed, and what a cancel is
# ---------------------------------------------------------------------------

def test_the_dialog_is_titled_open_and_handed_the_default_directory(picks, tmp_path):
    """`Opener.open`'s `new OpenDialog("Open", "")` (`:68`), and `:49`/`:51`'s argument.

    The title is `"Open"` — measured, and both of Fiji's dialogs carried it
    (`open-dialog-arm.tsv`, `open-dialog-win32.tsv`). The directory is
    `getDefaultDirectory()`, which is `None` on a fresh session and the stored folder
    after one successful open.
    """
    picks["answer"] = None
    opener.open()
    assert picks["calls"] == [("Open", None, None)]

    open_dialog.set_default_directory(str(tmp_path))
    picks["calls"].clear()
    opener.open()
    assert picks["calls"] == [("Open", str(tmp_path) + "\\", None)]


def test_a_cancel_opens_nothing_and_says_nothing(picks):
    """`OpenDialog.java:181-186` then `Opener.java:71` — and the silence is the point.

    A null `getFile()` leaves `name` null, `Opener.open()` returns without a message, and
    the status bar has been cleared by `:52`. Asserted as prevention: no image, no
    window, no log line, and `getLastName` untouched — where `getLastDirectory` **has**
    been overwritten, which is the asymmetry below.
    """
    picks["answer"] = None
    IJ.logs.clear()
    assert opener.open() is None
    assert WindowManager.current_image is None
    assert WindowManager.images == ()
    assert IJ.logs == []
    assert IJ.statuses[-1] == ""               # OpenDialog.java:52


def test_the_two_getters_disagree_about_a_cancel(picks):
    """`getDirectory` writes `lastDir` unconditionally; `getFileName` guards on non-null.

    `OpenDialog.java:205` against `:211,:214`. So after a cancelled dialog
    `getLastDirectory()` is `None` and `getLastName()` still holds the previous file —
    two adjacent methods that a summary would flatten into one rule.
    """
    open_dialog.set_last_name("earlier.tif")
    open_dialog.set_last_directory("C:\\earlier\\")
    picks["answer"] = None
    opener.open()
    assert open_dialog.get_last_directory() is None
    assert open_dialog.get_last_name() == "earlier.tif"


def test_a_cancel_does_not_move_the_default_directory(picks, tmp_path):
    """`:53-54`'s `if (name!=null)`, from the other side — and a mutant needed it.

    The success case below shows the directory being stored; only a cancel shows the guard.
    Dropping it survived a sweep, because nothing asked what a cancelled dialog leaves
    behind: a user who opens `C:\\work\\`, then cancels the next dialog, would find the next
    one *after that* pointing at `None` and resolving relative paths against the process's
    cwd instead. Two clicks apart from the cause.
    """
    open_dialog.set_default_directory(str(tmp_path))
    before = open_dialog.get_default_directory()
    assert before is not None
    picks["answer"] = None
    opener.open()
    assert open_dialog.get_default_directory() == before


def test_a_successful_open_stores_the_directory_two_different_ways(picks, tmp_path):
    """`:53-54`'s `setDefaultDirectory(dir)` — only on success, and normalised.

    `set_default_directory` runs its argument through `IJ.add_separator` and
    `set_last_directory` stores verbatim, so after one open the two getters agree by two
    different routes (see `set_default_directory`'s docstring). This is the test that
    pins the coincidence rather than relying on it.
    """
    target = write_o_tif(tmp_path)
    picks["answer"] = str(target)
    imp = opener.open()
    assert imp is not None
    assert open_dialog.get_default_directory() == str(tmp_path) + "\\"
    assert open_dialog.get_last_directory() == str(tmp_path) + "\\"
    assert open_dialog.get_last_name() == "o.tif"


def test_qts_forward_slashes_are_normalised_before_anything_stores_them(picks, tmp_path):
    """`ui/open_dialog.split_picked` — and the reason is `OpenDialog.java:174-175`.

    **Qt returns forward slashes on Windows where `FileDialog` returns backslashes.** Left
    alone, PyFiji would store `C:/work/` as the default directory, and the *next* dialog
    would trip ij1's `setDirectory` workaround — which on the team's install never fires,
    because both real sources of a directory (a previous dialog, and `dir.image`) hold
    backslashes. A behaviour difference invented by the port rather than inherited from it.

    Dropping the normalisation survived a sweep, because every other test here feeds
    `str(tmp_path)`, which on Windows already has backslashes. So this one feeds what Qt
    would actually hand back.
    """
    target = write_o_tif(tmp_path)
    picks["answer"] = str(target).replace("\\", "/")       # what Qt returns
    imp = opener.open()
    assert imp is not None
    stored = open_dialog.get_last_directory()
    assert "/" not in stored, f"a forward slash reached the stored directory: {stored!r}"
    assert stored == str(tmp_path) + "\\"
    # And the round trip: the next dialog is handed a directory ij1's `:174` leaves alone.
    picks["calls"].clear()
    picks["answer"] = None
    opener.open()
    assert picks["calls"] == [("Open", str(tmp_path) + "\\", None)]


def test_the_dialog_refuses_by_name_when_no_ui_is_installed():
    """No `install`, no dialog — and it says which call is missing.

    The suite's default state. Without this the AWT arm would fail somewhere inside Qt on
    a machine with no display, which is a worse message than a refusal.
    """
    open_dialog.show_listener = None
    with pytest.raises(NotTranscribed, match="ui/open_dialog.install"):
        opener.open()


# ---------------------------------------------------------------------------
# 5. The three helpers `Opener.open(String)` needs, and the duplicated six lines
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("path,expected", [
    ("C:\\a\\b.tif", True),                    # `:\` — the Windows case
    ("C:/a/b.tif", True),                      # `:/`
    ("/usr/a.tif", True),                      # a leading slash
    ("\\\\host\\share\\a.tif", True),          # a leading backslash, so UNC passes
    ("http://x/a.tif", True),                  # `://`
    ("b.tif", False),
    ("sub/b.tif", False),
    ("C:b.tif", False),                        # absolute to Windows, NOT to this rule
    (None, False),
])
def test_is_full_path_is_ij1s_five_tests_and_not_os_path_isabs(path, expected):
    """`Opener.java:287-292`. `C:b.tif` is the specimen that separates the two.

    Windows treats `C:b.tif` as drive-relative and `os.path.isabs` says False for it too
    — but `//host/share` is where they part: absolute to this rule on every platform,
    and `os.path.isabs` disagrees on Linux. Both are asserted rather than one.
    """
    assert opener.is_full_path(path) is expected


def test_make_full_path_prepends_the_default_directory_and_falls_back_to_cwd(tmp_path):
    """`Opener.java:274-285`, both fallbacks, in ij1's order.

    The concatenation is bare (`:280`), which is why `set_default_directory` normalises
    the separator on the way in — and the reason a `None` default reaches
    `Path.absolute()` rather than being an error is that a fresh session has no
    `dir.image`.
    """
    open_dialog.reset()
    assert opener.make_full_path(None) is None
    assert opener.make_full_path("C:\\a\\b.tif") == "C:\\a\\b.tif"
    # No default directory: the working directory, which is `absolute()`'s answer.
    assert opener.make_full_path("b.tif") == str(pathlib.Path("b.tif").absolute())
    open_dialog.set_default_directory(str(tmp_path))
    assert opener.make_full_path("b.tif") == str(tmp_path) + "\\b.tif"


@pytest.mark.parametrize("path,expected", [
    ("http://x/a.txt", True),
    ("http://x/a.ijm", True),
    ("http://x/a.htm", True),                  # in isText's list...
    ("http://x/dir/", True),                   # the trailing slash — a page, not a file
    ("http://x/page", True),                   # no extension at all
    ("http://x/a.tif", False),
    ("http://x/a.tiff", False),                # 5 characters: still an extension
    ("http://x/a.tiffff", True),               # 7: a web page
])
def test_is_text_is_eight_extensions_and_then_the_shared_tail(path, expected):
    """`Opener.java:294-306`.

    `.htm` is here and **not** in `getFileType`'s list (`:1387-1389`), which has `.html`
    alone — so a local `page.htm` sniffs as `TEXT` by the printable-prefix rule and a
    `page.html` as `JAVA_OR_TEXT` by name. Two paths to the same null read, by different
    branches.
    """
    assert opener.is_text(path) is expected


def test_the_extensionless_tail_is_shared_with_url_openers_and_agrees_everywhere():
    """**The six lines that appear twice in ij1**, and the reason they are one function.

    `Opener.isText`'s tail (`:299-305`) is byte for byte `URLOpener.noExtension`'s
    (`URLOpener.java:115-121`). #56 transcribed the second without noticing the first.
    Asserted as agreement over the specimens that discriminate each of the three clauses,
    including the boundary at exactly six characters — because a `>=6` mutation agrees
    everywhere except there.
    """
    from pyfiji.ij1 import url_opener

    discriminating = [
        "http://example.com/page",             # lastDot == -1
        "http://x/a.b/cd",                     # lastDot < lastSlash, and short enough
        "http://x/v1.2/page",                  # the same clause, caught by length anyway
        "http://x/a.tiff",                     # 5 — an extension
        "http://x/a.tiffx",                    # 6 — still an extension, `>6` not `>=6`
        "http://x/a.tiffxy",                   # 7 — a web page
        "noslashesatall.tif",
        "nodotsnoslashes",
    ]
    for s in discriminating:
        assert opener.looks_extensionless(s) == url_opener.no_extension(s), s
    # And the one place they must differ: `no_extension`'s own early return, which the
    # shared tail does not have.
    assert url_opener.no_extension("http://x/a.jpg?w=600") is False
    assert opener.looks_extensionless("http://x/a.jpg?w=600") is True


def test_the_trailing_slash_test_is_inert_and_here_is_the_sweep():
    """`Opener.java:298`'s `path.endsWith("/")` **cannot change any answer**.

    A mutation sweep deleted it and survived, and the survivor is correct: if a string ends
    in `/` then a slash exists, so `last_slash` is the final index; a dot can only be below
    that, so `looks_extensionless` returns `True` through one of its first two clauses
    whatever the extensions in front say. The two spellings agree on **every** input.

    Asserted rather than argued, over strings chosen to attack the proof from each side —
    a trailing slash with a dot in the last segment, one with a dot in a directory, one
    with a long apparent extension, one with no dot at all. `CONTEXT.md`'s twelfth caution
    is what asks for the proof rather than the claim; the second such line in the six
    duplicated ones (`no_extension`'s `lastSlash` reset is the other).
    """
    for s in ["http://x/dir/", "http://x/a.tif/", "http://x/dir.name/",
              "http://x/a.verylongext/", "http://x/", "/", "a/", "a.b/"]:
        assert opener.looks_extensionless(s) is True, s
        assert opener.is_text(s) is True, s
    # ...and the test in front of it is not inert for anything that does *not* end in `/`:
    # `.htm` is the specimen, and it is why the list is transcribed rather than reduced.
    assert opener.looks_extensionless("http://x/a.htm") is False
    assert opener.is_text("http://x/a.htm") is True


def test_decode_path_splits_on_the_forward_slash_first(picks):
    """`OpenDialog.java:190-201`, and the two edges a reading gets wrong.

    `'/'` is tried before `'\\'`, so a mixed path splits at its forward slash however far
    left that is. And the guard is `i>0`, not `i>=0`: `/f.tif` is the one input that
    separates the two spellings, and it comes back with an **empty** directory.
    """
    od = open_dialog.OpenDialog("Open", "C:\\a/b\\c.tif")
    assert (od.dir, od.name) == ("C:\\a/", "b\\c.tif")
    od = open_dialog.OpenDialog("Open", "/f.tif")
    assert (od.dir, od.name) == ("", "/f.tif")
    od = open_dialog.OpenDialog("Open", "f.tif")
    assert (od.dir, od.name) == ("", "f.tif")


def test_lookup_path_variable_is_the_identity_and_says_why(picks):
    """`OpenDialog.java:83-91` — inert with no macro interpreter, by proof.

    Every arm of its body needs `Interpreter.getInstance()` to be non-null, and PyFiji
    has no interpreter at all, so the function returns its argument for every input. Kept
    rather than deleted because the `&` strip at `:85` is what a macro layer will have to
    get right, and a deleted line is one nobody looks for.
    """
    for arg in (None, "", "&varname", "varname", "C:\\a\\b.tif", "nodot"):
        assert open_dialog.lookup_path_variable(arg) == arg


def test_the_windows_slash_rewrite_fires_where_ij1s_does(picks):
    """`OpenDialog.java:174-175`, a bug workaround with ij1's own comment on it.

    `FileDialog.setDirectory` mishandles forward slashes on Windows, so ij1 rewrites
    them before handing the directory over. Reproduced because the *stored* directory a
    later caller reads has been through it — and because `ui/open_dialog.split_picked`
    normalises Qt's slashes for the same reason, so that on this install the workaround
    keeps not firing exactly as it does not fire in Fiji.
    """
    picks["answer"] = None
    od = open_dialog.OpenDialog.with_default_dir("Open", "C:/a/b", "x.tif")
    assert od is not None
    assert picks["calls"] == [("Open", "C:\\a\\b", "x.tif")]


def test_the_three_argument_constructor_has_no_path_fallback(picks):
    """`OpenDialog.java:66-81` against `:36-62`, and the difference is measurable.

    The three-argument form reads only the **title**-keyed macro option (`:70`) — no
    `path=` fallback and no `lookupPathVariable` — and it does **not** call
    `setDefaultDirectory` afterwards. `measuring.md` records the first half as the reason
    a dialog-dismissing daemon has to cover this constructor: macro options cannot.
    """
    macro.set_options("path=C:\\from\\options.tif")
    picks["answer"] = None
    od = open_dialog.OpenDialog.with_default_dir("Open", "C:\\d", "x.tif")
    assert od.name is None                     # the dialog ran; `path=` was not consulted
    assert picks["calls"] == [("Open", "C:\\d", "x.tif")]

    # The two-argument form does consult it, and then shows nothing at all.
    picks["calls"].clear()
    od = open_dialog.OpenDialog("Open", "")
    assert (od.dir, od.name) == ("C:\\from\\", "options.tif")
    assert picks["calls"] == []

    # ...and the successful three-argument dialog leaves the default directory alone.
    open_dialog.reset()
    picks["answer"] = "C:\\picked\\y.tif"
    open_dialog.OpenDialog.with_default_dir("Open", "C:\\d", "x.tif")
    assert open_dialog.get_default_directory() is None


# ---------------------------------------------------------------------------
# 6. The measurement: three tables, and what has no reference pixel
# ---------------------------------------------------------------------------

def _table(name):
    lines = (ROOT / "docs" / "wayfinder" / name).read_text(
        encoding="utf-8").splitlines()
    header, *body = [ln.split("\t") for ln in lines if ln]
    return [dict(zip(header, row)) for row in body]


def env_value(key):
    for row in _table("open-dialog-env.tsv"):
        if row["key"] == key:
            return row["value"]
    raise AssertionError(f"{key!r} is not in open-dialog-env.tsv")


def test_the_measured_flag_is_false_at_all_three_moments():
    """Criterion 1, and the control that makes one reading evidence.

    A single sample cannot tell a settled value from one about to change, so the probe
    read the field at script start, after a three-second wait, and after the command ran.
    All three false. Fiji's own options layer *could* have moved it — the env table
    records that `net.imagej.legacy.OptionsSynchronizer` and
    `net.imagej.options.OptionsInputOutput` are both in this classpath, with the methods
    to do it — and it did not.
    """
    assert env_value("Prefs.useJFileChooser@t0") == "false"
    assert env_value("Prefs.useJFileChooser@t_after_3s_wait") == "false"
    assert env_value("Prefs.useJFileChooser@t_after_command") == "false"
    assert "isUseJFileChooser" in env_value(
        "net.imagej.options.OptionsInputOutput#*JFileChooser*")


def test_the_stored_bit_is_where_the_false_comes_from():
    """And it is the reason PyFiji reproduces no Windows override.

    `prefs.options` is 549601296 with bit 5 clear, so `Prefs.load` leaves the field false
    (`Prefs.java:561`). `ImageJ.java:214` would set it true and **every conjunct of its
    condition holds** — recorded in the same table — so the override did not fire. That
    is a Fiji-versus-ij1 fact, not a rule of ij1, and PyFiji reads the bit.
    """
    assert env_value("JFILE_CHOOSER (1<<5) in the stored options") == "false"
    assert env_value("override would fire (all conjuncts)") == "true"
    assert env_value("IJ.isWindows()") == "true"
    assert env_value("Prefs.jFileChooserSettingChanged") == "false"
    assert env_value("frame.height>108") == "true"
    stored = int(env_value("IJ_Prefs.txt prefs.options"))
    assert stored & prefs.JFILE_CHOOSER_BIT.mask == 0
    assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is False


def test_the_override_did_not_fire_and_isResizable_is_the_clean_witness():
    """Two discriminators were recorded and **they disagree**, which is the finding.

    `setResizable(false)` (`ImageJ.java:200`) is the only such call in the file and
    `java.awt.Frame` defaults to resizable, so `isResizable()==true` says `:198`'s block
    never ran. `setIcon()` at `:199` is inside the *same* block, yet `getIconImage()` is
    non-null — because `net.imagej.legacy.IJ1Helper` and
    `net.imagej.patcher.LegacyExtensions` also set a window icon, so that witness is
    contaminated. Recording two is what revealed one was unusable; a probe that recorded
    only the icon would have concluded the opposite.
    """
    assert env_value("frame.isResizable() -- false iff :200 ran") == "true"
    assert env_value("frame.getIconImage()!=null -- iff :199 ran") == "true"
    assert env_value("ImageJ.embedded (private, :122)") == "true"
    assert env_value("ImageJ.STANDALONE, EMBEDDED, NO_SHOW") == \
        "STANDALONE=0, EMBEDDED=1, NO_SHOW=2"


def test_prefs_useFileChooser_is_the_other_flag_and_it_is_dead():
    """Criterion 2, and it is recorded in **three** places a reader might arrive at.

    The two flags are one character apart in the field name, are in *different* packed
    words, and have **opposite values** on this install. `Prefs.useFileChooser` measures
    true, defaults on for every non-Mac platform (`Prefs.java:584`), and is read by
    nothing in ij1 but `Options.java`'s own checkbox — the dead-preference shape #33
    recorded, here with the aggravation that the live one is nearly its homonym.
    """
    assert env_value("Prefs.useFileChooser@t0") == "true"
    assert env_value("Prefs.useJFileChooser@t0") == "false"
    assert prefs.bit(prefs.USE_FILE_CHOOSER_BIT) is True
    assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is False
    # Different words, and `bit()` picks the word off membership — so a bit of `options2`
    # missing from `OPTIONS2_BITS` would be masked against `options` and read a
    # *different* preference's value. That was empty until #61.
    assert prefs.USE_FILE_CHOOSER_BIT in prefs.OPTIONS2_BITS
    assert prefs.JFILE_CHOOSER_BIT in prefs.OPTIONS_BITS
    # Position 1 in *both* words, which is what makes the mis-membership silent: read
    # against `options` it would return `ANTIALIASING`'s bit, and that is a real value.
    assert prefs.USE_FILE_CHOOSER_BIT.position == prefs.ANTIALIASING_BIT.position
    assert prefs.USE_FILE_CHOOSER_BIT.field == "Prefs.useFileChooser"
    assert prefs.JFILE_CHOOSER_BIT.field == "Prefs.useJFileChooser"
    for word in ("DEAD in 1.54p", "Options.java:124"):
        assert word in prefs.USE_FILE_CHOOSER_BIT.note


def test_the_command_table_maps_the_label_to_commands_open():
    """Fiji does not override this row, measured rather than assumed.

    `File ▸ Import`'s forty-one Fiji rows have no props value at all, so "Fiji leaves ij1's
    table alone" is not something to take for granted per row.
    """
    assert env_value('Menus.getCommands().get("Open...")') == 'ij.plugin.Commands("open")'
    assert env_value('Menus.getShortcuts().get("O")') == LABEL


def test_both_arms_were_driven_through_the_click_path():
    """Criterion 1's *"through the click path"*, and the boundary rather than a sample.

    `IJ.doCommand` is `new Executer(command, null)` — the same constructor
    `ImageJ.actionPerformed` uses — so the two rows are the fork's own behaviour and not
    a stand-in for it. Ambient gives AWT; forced true gives Swing, and the chooser's
    `isMultiSelectionEnabled()` says it is `Opener.openMultiple`'s and not `jOpen`'s.
    """
    arms = {row["case"]: row for row in _table("open-dialog-arm.tsv")}
    assert set(arms) == {"ambient", "forced-true"}

    ambient = arms["ambient"]
    assert ambient["useJFileChooser"] == "false"
    assert ambient["macroRunning"] == "false"
    assert ambient["window_class"] == "java.awt.FileDialog"
    assert ambient["is_FileDialog"] == "true"
    assert ambient["title"] == "Open"
    assert ambient["modal"] == "true"

    forced = arms["forced-true"]
    assert forced["useJFileChooser"] == "true"
    assert forced["window_class"] == "javax.swing.JDialog"
    assert forced["chooser"] == "JFileChooser"
    assert forced["multi_select"] == "true"      # so: openMultiple, not jOpen


def test_java_reports_nothing_about_the_native_dialogs_size():
    """**The concrete evidence that this window has no Java reference pixel.**

    `java.awt.FileDialog.getSize()` came back `0x0` while the dialog was on screen at
    571x424. That zero is not a failed read — it is what Java knows about a window the
    shell owns, and it is why neither the widget nor the renderer kind of reference pixel
    reaches this surface. The Swing arm, by contrast, reports a real 598x436.
    """
    arms = {row["case"]: row for row in _table("open-dialog-arm.tsv")}
    assert arms["ambient"]["size"] == "java.awt.Dimension[width=0,height=0]"
    assert arms["forced-true"]["size"] == "java.awt.Dimension[width=598,height=436]"


def test_windows_names_the_ambient_dialog_a_shell_common_dialog():
    """The second authority, and the one that can tell the two arms apart by construction.

    A shell common dialog is class `#32770` with a `SHELLDLL_DefView` descendant; a Swing
    chooser is `SunAwtDialog` with **no child window at all**, because every widget in it
    is painted by Java2D. Twelve child classes against zero is the sharpest form of *"one
    of these is drawn by the platform and the other is not"*.
    """
    rows = _table("open-dialog-win32.tsv")
    by_case: dict[str, list[dict]] = {}
    for row in rows:
        by_case.setdefault(row["case"], []).append(row)
    assert set(by_case) == {"ambient", "forced-true"}

    ambient = [r for r in by_case["ambient"] if r["win32_class"] == "#32770"]
    assert len(ambient) == 1
    assert "SHELLDLL_DefView" in ambient[0]["child_classes"]
    assert int(ambient[0]["child_count"]) >= 10
    assert ambient[0]["visible"] == "True"
    assert ambient[0]["title"] == "Open"
    assert "native shell common dialog" in ambient[0]["verdict"]

    swing = [r for r in by_case["forced-true"] if r["win32_class"] == "SunAwtDialog"]
    assert len(swing) == 1
    assert swing[0]["child_classes"] == "none"
    assert int(swing[0]["child_count"]) == 0

    # The control: the ImageJ frame is in both cases, so an empty enumeration and a
    # failed one are distinguishable — and its 625x116 is #42's own measurement.
    for case in by_case.values():
        frames = [r for r in case if r["win32_class"] == "SunAwtFrame"]
        assert any(r["size"] == "625x116" for r in frames)


def test_install_reconnects_when_the_marshal_object_is_replaced(picks):
    """**The guard remembers the object, not a boolean** — and a boolean hung the suite.

    `command_thread._marshal` is a module global that `tests/test_command_marshal.py`
    deliberately resets, so `marshal()` can return a *different* object than the one
    `install` connected to. A flag reading "already connected" about an object that no
    longer exists means the next emit reaches nobody, `_show` waits on its
    `threading.Event` forever, and a test that passes alone stalls the suite — which is
    exactly what #61 did at 57%, found with
    `faulthandler.dump_traceback_later(60, file=..., exit=True)`.

    Driven here rather than argued: replace the Marshal the way that file does, install
    again, and check the emit still arrives. And check the other direction too — installing
    twice against the *same* object must not double-connect, or one command opens two
    dialogs.

    **The unreachable case is asserted as an error, not as a hang.** A mutant that made the
    guard boolean-shaped used to be "caught" by stalling the run, which is not catching it —
    a sweep cannot tell a hang from a slow pass, and neither can a person. `_show` now
    checks that a same-thread emit was delivered before it waits, so the mutant fails in
    milliseconds with a sentence naming the cause.
    """
    from pyfiji.ui import command_thread

    saved = command_thread._marshal
    try:
        # A replaced Marshal with **no** install: the emit reaches nobody, and that must be
        # an error rather than a wait. This is the shape the stale guard produced.
        command_thread._marshal = None
        picks["answer"] = None
        with pytest.raises(RuntimeError, match="nothing received it"):
            opener.open()
        assert picks["calls"] == []

        # ...and after installing against the new object, it works again.
        open_dialog_ui.install(None)
        opener.open()
        assert picks["calls"] == [("Open", None, None)]

        # The same Marshal twice: exactly one receiver, so exactly one call.
        open_dialog_ui.install(None)
        open_dialog_ui.install(None)
        picks["calls"].clear()
        opener.open()
        assert picks["calls"] == [("Open", None, None)]
    finally:
        command_thread._marshal = saved
        open_dialog_ui.install(None)


def test_the_tools_own_check_passes_and_it_couples_the_tables_to_the_bits():
    """`tools/native_filedialog.py --check`, as a test — the rule ADR 0015 states.

    It reads all three panes, not just the one it produced: a `--check` that validated
    only its own output would let the other two rot, which is how
    `awt-peer-metrics.tsv` came to be cited for a claim it could not answer (#60). And its
    last section asserts the measurement against `ij1/prefs.py`'s bits, so flipping
    `JFILE_CHOOSER_BIT.loaded` or moving `USE_FILE_CHOOSER_BIT` out of `OPTIONS2_BITS`
    fails here.
    """
    import native_filedialog as nf

    assert nf.check() == 0


def test_no_capture_of_the_dialog_is_committed_and_that_is_deliberate():
    """Criterion 6, asserted as an **absence with a reason** rather than as prose.

    The platform rung is reachable — `tools/menuband.py` captures any GDI-drawn window —
    and it is declined, because a shell file dialog draws this machine's own folder
    listing and its address bar spells the default directory. So the reference for this
    window is its class, its child classes and its geometry, and its appearance has none.
    A future ticket that adds a PNG here has to delete this test, which is the point.
    """
    captures = sorted((ROOT / "docs" / "wayfinder").glob("open-dialog*.png"))
    assert captures == []
    doc = (ROOT / "src" / "pyfiji" / "ui" / "open_dialog.py").read_text(encoding="utf-8")
    assert "redaction leak" in doc
    assert "reachable, and **declined**" in doc
