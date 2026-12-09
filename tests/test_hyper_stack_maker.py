"""One class, two submenus, and a checkbox that decides whether the row is buildable — #370.

`ij.plugin.HyperStackMaker` backs `File ▸ New ▸ Hyperstack...` and
`Image ▸ Hyperstacks ▸ New Hyperstack...`. `docs/wayfinder/command-effects.tsv:5` and `:208`
record both `OK` and `invariant` on both of ADR 0014's specimens, with the **same**
`after_*` string — the row makes an image out of nothing, so the precondition cannot reach
it. Both rows run.

Findings: `docs/wayfinder/hyper-stack-maker-rows.md`.

§1 IS THE ONE THAT DECIDED THE TICKET, AND IT IS TWO DIGESTS
============================================================
`docs/wayfinder/macro-fork.tsv:5` and `:208` file both rows as `checkbox+get-options` with
the note *one arm of two*: under `IJ.run` every `addCheckbox` reads **clear**
(`GenericDialog.java:1340-1352`), and this class's shipped default has `Label images`
**ticked**. Which arm the committed cell holds is therefore a real question, and it is one
this class can answer in pixels: the labelled arm blacks every plane, draws a 24 px string
into it and writes `"c,z,t"` slice labels, and the clear arm leaves 60 zeroed planes with no
labels at all.

Both digests in the cell say *clear*, and §1's tests recompute them from the committed
string rather than quoting them:

    img.px      SHA-256 of 400·300·60 zero bytes
    img.labels  SHA-256 of "|null" sixty times

So the arm PyFiji has to reproduce is the one that does not reach the text, and
`hyper_stack_maker.label_hyperstack` refuses the other by name.

§3 IS THE PREFERENCE, WHICH IS A WHOLE DIALOG IN ONE STRING
===========================================================
`Prefs.get("hyperstack.new", defaults)` and `Tools.split` (`HyperStackMaker.java:19-33`).
Eight fields, one whole-string fallback that fires only on a **short** string, and six
per-field `Tools.parseDouble` defaults that make a malformed one degrade field by field. The
two `Macro.getOptions()` reads are §4's: the first throws the preference away and the second
suppresses the write-back, which is `NewImage`'s `if (!IJ.isMacro())` guard done with the
other predicate.
"""
from __future__ import annotations

import hashlib
import pathlib
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (commands, executer, generic_dialog,        # noqa: E402
                        hyper_stack_maker, image_plus, image_stack, macro, prefs)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

NEW = "Hyperstack..."
HYPERSTACKS = "New Hyperstack..."

ROWS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this class's one static and the macro table.

    `hyper_stack_maker.STATICS["title"]` is `HyperStackMaker.java:13`, a `private static
    String` that `showDialog` writes at `:71` — so a test that renamed it would decide the
    next test's `img.title`. `reset_statics` is the one line that puts it back, and it exists
    for that reason (`duplicator.reset_statics`' argument).
    """
    saved_name = threading.current_thread().name
    yield
    hyper_stack_maker.reset_statics()
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    generic_dialog.measurer = None
    generic_dialog.show_listener = None
    IJ.logs.clear()


def cell(key, label, specimen="a"):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    for part in ROWS[label][f"after_{specimen}"].split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


def _crude(text, font=None):
    """A text measurer for tests that are not measuring text.

    `GenericDialog.layout` needs one before `show_dialog` reaches the listener, and not one
    assertion in this file is a coordinate — `docs/wayfinder/dialog-position.md` is where the
    real numbers are. `tests/test_new_image.py`'s own stand-in says the same thing.
    """
    return 7 * len(text)


def _driven(label, options="path=x"):
    """One row, through the door and on the arm `tools/command_effects.js` drove it on.

    `IJ.run(label, "path=…")` sets three things (`IJ.java:315-324`) and each one matters to
    a different line of this class: the **options entry** is what makes every checkbox read
    clear, the **thread name** is what makes `Macro.getOptions()` answer at all
    (`Macro.java:86-95`), and `macroRunning` is what `showDialog:55` reads. `executer.run` is
    PyFiji's `IJ.run` and owns the third; the other two are set here, as the harness's
    `IJ.run` call sets them.
    """
    shown = []
    image_plus.show_listener = shown.append
    threading.current_thread().name = "Run$_test_hyper_stack_maker"
    macro.set_options(options)
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    assert len(shown) == 1, "`:47` shows exactly one image"
    return shown[0]


def _pixels(imp):
    stack = image_stack.stack_of(imp)
    return b"".join(np.asarray(stack.get_processor(i).pixels, dtype=np.uint8).tobytes()
                    for i in range(1, imp.stack_size() + 1))


def _labels(imp):
    """`command_effects.js`' `labelsDigest` (`:1204-1210`), spelled in Python.

    `"|" + getSliceLabel(i)` down the stack, and an unlabelled slice contributes the four
    characters Nashorn's string concatenation makes of a Java `null`. That is the term this
    file's §1 turns on, so it is written out rather than approximated.
    """
    stack = image_stack.stack_of(imp)
    out = ""
    for i in range(1, imp.stack_size() + 1):
        label = stack.get_slice_label(i)
        out += "|" + ("null" if label is None else label)
    return out


def _sha8(data):
    return hashlib.sha256(data).hexdigest()[:8]


def _untick(dialog):
    """A viewer who clears `Label images` and presses OK — the gesture §2 is about.

    `generic_dialog.show_listener` is the seam a click arrives through, and a checkbox's
    state is the `Cell` the listener is handed (`generic_dialog.Cell.state`), so this is the
    same write a Qt checkbox makes. Without it, the dialog's own default takes the refusal.
    """
    assert len(dialog.checkbox) == 1, "`:67`, the one checkbox this dialog has"
    dialog.checkbox[0].state = False


def _cancel(dialog):
    """`gd.wasCanceled()` true — the arm `:69-70` returns `False` from."""
    dialog.was_canceled = True


# ---------------------------------------------------------------------------
# §1. The two digests, and which arm they prove
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("label", [NEW, HYPERSTACKS])
def test_both_rows_reproduce_the_cells_pixel_digest(label):
    """`img.px`, `command-effects.tsv:5` and `:208` — and it is the arm test.

    `stackDigest` is SHA-256 over every plane's bytes (`tools/command_effects.js:1197-1203`),
    so a digest is a claim about 720,000 bytes and not about a shape. The labelled arm cannot
    produce this one: `type2` would carry `ramp`, which selects `FILL_RAMP`, and
    `labelHyperstack` would then black two bands and draw text into the rest.
    """
    imp = _driven(label)
    assert _sha8(_pixels(imp)) == cell("img.px", label)
    assert (imp.width, imp.height) == (400, 300)
    assert imp.stack_size() == 60 == 3 * 4 * 5


@pytest.mark.parametrize("label", [NEW, HYPERSTACKS])
def test_both_rows_reproduce_the_cells_slice_label_digest(label):
    """`img.labels`, and it is the **discriminating** half of §1.

    `img.px` would also match a labelled run whose text happened to be clipped away — which
    is exactly what `docs/wayfinder/new-image-reference.tsv:776` records at 5x3. This one
    cannot: `labelHyperstack` writes a slice label for **every** plane before it draws
    anything (`HyperStackMaker.java:103-104`), so a labelled 3/4/5 stack digests the sixty
    `"c,z,t"` strings and an unlabelled one digests sixty nulls. The cell is the second.
    """
    imp = _driven(label)
    assert _sha8(_labels(imp).encode()) == cell("img.labels", label)
    assert _labels(imp) == "|null" * 60


def test_the_labelled_arms_digest_is_a_different_number():
    """The other arm computed, so §1's claim is a comparison and not an assertion.

    A test that only checked the cell's digest would pass against an implementation that
    could not tell the arms apart at all. This spells `labelHyperstack`'s labels — its own
    `channel`/`slice`/`frame` odometer, `:159-167` — and requires the two digests to differ.
    """
    labels, c, z, t = [], 1, 1, 1
    for _ in range(60):
        labels.append('"%d,%d,%d"' % (c, z, t))
        c += 1
        if c > 3:
            c, z = 1, z + 1
            if z > 4:
                z, t = 1, t + 1
                if t > 5:
                    t = 1
    labelled = _sha8("".join("|" + s for s in labels).encode())
    assert labelled != cell("img.labels", NEW)
    assert labelled == "795c8580", "the arm the cell does not hold, computed here"


@pytest.mark.parametrize("label", [NEW, HYPERSTACKS])
def test_the_rest_of_the_cell_is_reproduced_too(label):
    """Nine more terms of `after_a`, so the two digests are not carrying the whole claim."""
    imp = _driven(label)
    assert str(imp.width) == cell("img.w", label)
    assert str(imp.height) == cell("img.h", label)
    assert str(imp.bit_depth()) == cell("img.bd", label)
    assert str(imp.stack_size()) == cell("img.n", label)
    assert "%d,%d,%d" % (imp.n_channels, imp.n_slices, imp.n_frames) == cell("img.dims", label)
    assert imp.title == cell("img.title", label)
    assert cell("img.ovl", label) == "none", "no overlay, which the labelled arm sets at :170"
    assert imp.overlay is None
    assert cell("img.chg", label) == "0" and imp.changes is False


@pytest.mark.parametrize("label", [NEW, HYPERSTACKS])
def test_the_macro_fork_table_already_said_this_row_had_two_arms(label):
    """`docs/wayfinder/macro-fork.tsv:5` and `:208`, read rather than restated.

    #144's instrument is static — it finds the fork *sites* and names the two arms — and it
    cannot say which arm a cell holds. §1's digests are the reading it was waiting for, so
    this test pins the premise: the row is filed as a checkbox fork, and its two arms are
    written as *all unticked* against *the shipped defaults*.
    """
    fork = {r["label"]: r for r in cs.read_tsv("macro-fork.tsv")}[label]
    assert "checkbox" in fork["families"]
    assert "checkbox=all unticked" in fork["reference_arm"]
    assert "checkbox=the shipped defaults" in fork["click_arm"]
    assert fork["verdict"] == "one arm of two"


# ---------------------------------------------------------------------------
# §2. The arm the cell does not hold
# ---------------------------------------------------------------------------

def test_the_shipped_default_ticks_the_box_the_harness_read_clear():
    """`:10`'s eighth field is `1`, and `:32-33` is what reads it.

    This is the whole of why the two arms are worth telling apart: the arm the reference
    measured is the one a *user* has to go out of their way to select.
    """
    assert hyper_stack_maker.DEFAULTS.split()[-1] == "1"
    maker = hyper_stack_maker.HyperStackMaker()
    macro.set_options(None)
    generic_dialog.measurer = lambda: _crude
    generic_dialog.show_listener = lambda dialog: None
    assert maker.show_dialog() is True
    assert maker.label is True, "a click that touches nothing leaves the box ticked"


def test_the_label_arm_runs_and_draws_the_labels_it_used_to_refuse():
    """`label_hyperstack`, and the mechanism `Show LUT` refuses on turned out not to be it.

    `ImageProcessor.drawString` rasterises through a `BufferedImage` and a `Graphics2D`
    (`ImageProcessor.java:1439-1467`), and this arm used to refuse by naming that. Batch
    2026-12-09 (W1-W3) measured the 24 px face into `glyph_pixels.txt` — the size
    `labelHyperstack`'s `TextRoi` uses — so the arm now draws through the atlas instead,
    and the refusal was retired rather than relocated.
    """
    maker = hyper_stack_maker.HyperStackMaker()
    macro.set_options(None)
    generic_dialog.measurer = lambda: _crude
    generic_dialog.show_listener = lambda dialog: None
    shown = []
    image_plus.show_listener = shown.append
    maker.run("")
    assert len(shown) == 1
    imp = shown[0]
    # The dialog's shipped defaults, which the refusal message used to report as "the built
    # half": 400x300 over 3 channels, 4 slices, 5 frames.
    assert (imp.width, imp.height) == (400, 300)
    assert imp.image_stack_size() == 3 * 4 * 5
    # One `TextRoi` per plane plus the single `Channels` instruction roi `:147-166` adds
    # once for the whole stack — 60 + 1, not 60 and not 1.
    assert len(imp.overlay) == 3 * 4 * 5 + 1
    texts = [roi.text for roi in imp.overlay]
    assert texts[0] == "c=001, z=001, t=001, i=0001"
    assert texts[-1] == "c=003, z=004, t=005, i=0060"
    assert sum(t.startswith("Press shift-z") for t in texts) == 1


def test_the_label_arm_is_reached_through_the_door_ij1_calls_it_through():
    """`IJ.java:2351` is `HyperStackMaker.labelHyperstack(imp)`, and PyFiji's is a call too.

    Before #370 the sentence lived inline in `IJ.create_image_hyperstack`, because the class
    did not exist. Asserting through the **call** rather than through a message is what keeps
    the two doors — a `label` type string and a ticked checkbox — answering as one.
    """
    through_type = IJ.create_image_hyperstack("t", "8-bit label", 5, 3, 1, 2, 1)
    assert [through_type._stack.get_slice_label(i + 1) for i in range(2)] == [
        '"1,1,1"', '"1,2,1"'], "the quotes are inside the label (HyperStackMaker.java:168)"
    assert len(through_type.overlay) == 2

    direct = IJ.create_image_hyperstack("t", "8-bit", 5, 3, 1, 2, 1)
    assert direct.overlay is None or len(direct.overlay) == 0
    hyper_stack_maker.label_hyperstack(direct)
    assert [direct._stack.get_slice_label(i + 1) for i in range(2)] == [
        '"1,1,1"', '"1,2,1"']
    assert len(direct.overlay) == 2


def test_the_reference_for_the_labelled_arm_cannot_see_the_call_that_stops_it():
    """`new-image-reference.tsv:776`, and it is why the refusal is whole rather than partial.

    At 5x3 `yloc=30` exceeds the height, so the two `fill`s cover the plane and the text is
    clipped away: the labelled row's `slices_md5` is the **unlabelled** row's, digest for
    digest. A transcription that built everything except `drawString` would match this
    reference exactly and be wrong at the 400x300 the menu row actually makes.
    """
    ref = [r for r in cs.read_tsv("new-image-reference.tsv") if r["group"] == "ij7"]
    labelled = [r for r in ref if r["arg"] == "8-bit label" and r["slices"] == "1/2/1"]
    plain = [r for r in ref if r["arg"] == "8-bit" and r["slices"] == "1/2/1"]
    assert len(labelled) == 1 and len(plain) == 1
    assert labelled[0]["slices_md5"] == plain[0]["slices_md5"]
    assert labelled[0]["labels"] == '"1,1,1"|"1,2,1"', "the quotes are inside the label"
    assert plain[0]["labels"] == "~|~"


# ---------------------------------------------------------------------------
# §3. The preference, which is a whole dialog in one string
# ---------------------------------------------------------------------------

def test_the_default_is_spelled_twice_and_the_two_spellings_agree():
    """`HyperStackMaker.java:10` is the class's field; `prefs.HYPERSTACK_NEW` is the registry.

    ij1 passes the field as `Prefs.get`'s second argument, so there is one string in ij1 and
    two here — the registry serves defaults itself. This is the oracle that keeps the
    duplication from drifting, and it is the reason the duplication is allowed.
    """
    assert prefs.HYPERSTACK_NEW.default == hyper_stack_maker.DEFAULTS
    assert prefs.HYPERSTACK_NEW.dotted, "`Prefs.set`'s KEY_PREFIX, Prefs.java:226-233"
    assert prefs.HYPERSTACK_NEW.timing == prefs.CALL_SITE
    assert prefs.HYPERSTACK_NEW.persisted, "read at :19, written at :50"
    # `.zproject.method`'s shape exactly — a dotted key a *command* reads and writes, which
    # is why it is not in `prefs.REGISTRY`: that tuple is the keys the **startup** read
    # serves, and `tests/test_prefs.py` asserts its dotted members are one.
    assert prefs.HYPERSTACK_NEW not in prefs.REGISTRY
    assert prefs.ZPROJECT_METHOD not in prefs.REGISTRY


def test_a_short_preference_is_the_only_one_discarded_whole():
    """`:23-24`, and the guard is on the token **count** and never on the values.

    So three tokens re-read the shipped string and eight nonsense ones do not — each of the
    six numeric fields falls back on its own, through `Tools.parseDouble`'s second argument.
    The difference is visible in the two *strings*, which the numbers cannot show: a short
    preference gives back `DEFAULTS`' `8-bit Color` and a long malformed one keeps its own.

    Driven with the options table **clear**, because `:20-21` throws the preference away
    before it is split and the macro arm would answer `DEFAULTS` to both inputs for a reason
    that has nothing to do with this guard.
    """
    prefs.set(prefs.HYPERSTACK_NEW, "one two three")
    short = _fields_from_preference()
    assert (short.type, short.mode) == ("8-bit", "Color"), "`:24` re-split DEFAULTS"
    assert (short.width, short.height) == (400, 300)

    prefs.set(prefs.HYPERSTACK_NEW, "16-bit Grayscale a b c d e f")
    long_enough = _fields_from_preference()
    assert (long_enough.type, long_enough.mode) == ("16-bit", "Grayscale"), "kept, :25-26"
    assert (long_enough.width, long_enough.height) == (400, 300), "each field alone, :27-28"


def _fields_from_preference():
    """`run`'s first fifteen lines without the dialog — the parse, isolated.

    `run` reads the preference and then opens a dialog, and the dialog is what this section
    is not about. Driving `show_dialog` through a listener that cancels leaves the eight
    parsed fields on the instance, which is where `:25-33` put them.
    """
    maker = hyper_stack_maker.HyperStackMaker()
    macro.set_options(None)
    generic_dialog.measurer = lambda: _crude
    generic_dialog.show_listener = _cancel
    macro.reset_abort()
    maker.run("")
    macro.reset_abort()
    return maker


def test_every_numeric_field_falls_back_on_its_own():
    """Six `Tools.parseDouble(prefs[i], default)` calls, `:27-32`, each with its own number."""
    prefs.set(prefs.HYPERSTACK_NEW, "32-bit Composite x x x x x 1")
    maker = _fields_from_preference()
    assert (maker.type, maker.mode) == ("32-bit", "Composite"), "the two strings are taken raw"
    assert (maker.width, maker.height) == (400, 300)
    assert (maker.c, maker.z, maker.t) == (3, 4, 5)
    assert maker.label is True


def test_the_label_field_is_compared_to_one_rather_than_tested_for_truth():
    """`:33`'s `labelInt==1?true:false`, which is not `!=0`.

    A file holding `2` clears the box where the obvious rewrite would set it, and the two
    readings disagree on every value but 0 and 1.
    """
    for value, wanted in (("1", True), ("0", False), ("2", False), ("-1", False)):
        prefs.set(prefs.HYPERSTACK_NEW, "8-bit Color 400 300 3 4 5 " + value)
        assert _fields_from_preference().label is wanted, value


def test_a_hand_edited_nan_is_a_zero_and_not_a_traceback():
    """`_narrow`, and it is the JLS where Python would raise.

    `Tools.parseDouble` hands back whatever `Double.parseDouble` accepted, and it accepts
    `NaN` and `Infinity`. Java's `(int)` makes those 0 and `Integer.MAX_VALUE`; `int()` makes
    them a `ValueError` and an `OverflowError`. The preference file is user-editable, so both
    are reachable from the one place this class reads a number it did not write.
    """
    assert hyper_stack_maker._narrow(float("nan")) == 0
    assert hyper_stack_maker._narrow(float("inf")) == 2147483647
    assert hyper_stack_maker._narrow(float("-inf")) == -2147483648
    assert hyper_stack_maker._narrow(7.9) == 7 and hyper_stack_maker._narrow(-7.9) == -7
    prefs.set(prefs.HYPERSTACK_NEW, "8-bit Color NaN 300 3 4 5 0")
    assert _fields_from_preference().width == 0


# ---------------------------------------------------------------------------
# §4. `Macro.getOptions()` is read twice, for two different reasons
# ---------------------------------------------------------------------------

def test_macro_options_throw_the_preference_away_at_the_top():
    """`:20-21`. A remembered dialog cannot move what a scripted row builds."""
    prefs.set(prefs.HYPERSTACK_NEW, "16-bit Grayscale 64 48 2 2 2 0")
    imp = _driven(NEW)
    assert (imp.width, imp.height) == (400, 300), "DEFAULTS, not the preference"
    assert imp.bit_depth() == 8


def test_macro_options_suppress_the_write_back_at_the_bottom():
    """`:48-51`, and it is `NewImage.java:436`'s guard with the other predicate.

    So a scripted hyperstack leaves the remembered dialog alone and a clicked one moves it —
    the only reason the distinction is observable at all.
    """
    prefs.set(prefs.HYPERSTACK_NEW, "16-bit Grayscale 64 48 2 2 2 0")
    _driven(NEW)
    assert prefs.get(prefs.HYPERSTACK_NEW) == "16-bit Grayscale 64 48 2 2 2 0"


def test_a_clicked_row_writes_the_eight_fields_back():
    """`:49-50`, the string rebuilt from the instance rather than from what was read.

    Whitespace-joined in the order `:22-33` reads it back, so the round trip is the assertion:
    what `run` writes, the next `run` parses into the same eight values. Driven from a
    **short** preference, because that is the one input whose written-back form differs from
    what was stored — three tokens in, `DEFAULTS`' eight out.

    The dialog is answered by a listener that clears `Label images`, which is the gesture a
    user has to make for this row to reach `:45` at all. That it is a gesture rather than a
    default is §2's finding.
    """
    prefs.set(prefs.HYPERSTACK_NEW, "one two three")
    image_plus.show_listener = lambda imp: None
    macro.set_options(None)
    generic_dialog.measurer = lambda: _crude
    generic_dialog.show_listener = _untick
    hyper_stack_maker.HyperStackMaker().run("")
    assert prefs.get(prefs.HYPERSTACK_NEW) == "8-bit Color 400 300 3 4 5 0"
    # And the round trip: what was written parses back into the same eight fields.
    generic_dialog.show_listener = _cancel
    macro.reset_abort()
    maker = hyper_stack_maker.HyperStackMaker()
    maker.run("")
    macro.reset_abort()
    assert (maker.type, maker.mode, maker.width, maker.height,
            maker.c, maker.z, maker.t, maker.label) == (
        "8-bit", "Color", 400, 300, 3, 4, 5, False)


def test_the_title_static_survives_the_run():
    """`:13` and `:71` — a `private static` the dialog writes and `run` reads.

    Both rows open on `HyperStack` and the cell's `img.title` is that word, so the static's
    initial value is measured even though its *persistence* is not.
    """
    assert hyper_stack_maker.STATICS["title"] == "HyperStack"
    imp = _driven(NEW)
    assert imp.title == "HyperStack"
    assert hyper_stack_maker.STATICS["title"] == "HyperStack"


def test_a_macro_title_key_is_rewritten_into_the_field_the_dialog_reads():
    """`:55-57`, `options.replace("title=", "name=")` — the one line that rewrites its caller.

    `getNextString` keys on the field's label, which is `Name:`, so a macro saying `title=`
    would otherwise be read by no widget in this dialog at all — and the image would come
    back called `HyperStack` with no complaint anywhere.

    **Both keys are asserted, because `:55` is gated on `IJ.isMacro()` and not on
    `Macro.getOptions()`.** Those two disagree on exactly one door: `IJ.doCommand`, the click
    path, sets neither, and `IJ.run` sets both (`IJ.java:323`, `:315`), so the rewrite is
    reachable from every door that has options to rewrite. `IJ.is_macro`'s own docstring is
    where the pair is written down.
    """
    assert IJ.is_macro() is False, "the flag `executer.run` sets is not set outside it"
    assert _driven(NEW, "title=Renamed").title == "Renamed"
    assert hyper_stack_maker.STATICS["title"] == "Renamed"
    assert _driven(NEW, "name=Direct").title == "Direct", "the field's own key needs no rewrite"


# ---------------------------------------------------------------------------
# §5. The dialog's three clamps and its one refusal
# ---------------------------------------------------------------------------

def test_the_three_dimension_fields_clamp_up_and_the_two_sizes_do_not():
    """`:77`, `:79`, `:81` against `:83-85` — two answers to the same kind of bad input.

    `NewImage.showDialog` splits the same way over four fields (`:431-434`); this dialog has
    five on the clamping side and the same two on the refusing one.
    """
    maker = hyper_stack_maker.HyperStackMaker()
    assert _answer(maker, "name=Z type=8-bit channels=0 slices=0 frames=0") is True
    assert (maker.c, maker.z, maker.t) == (1, 1, 1)

    maker = hyper_stack_maker.HyperStackMaker()
    IJ.logs.clear()
    assert _answer(maker, "name=Z type=8-bit width=0 height=64") is False
    assert maker.width == 0, "the field keeps the refused value; :49 is never reached"
    assert IJ.last_error_message == "Width and height must be >0"


def test_a_fractional_field_truncates_toward_zero():
    """`(int)gd.getNextNumber()` at `:74-80`, six times — `_narrow` again, from the dialog."""
    maker = hyper_stack_maker.HyperStackMaker()
    assert _answer(maker, "name=Z width=7.9 height=5.2 channels=2.8") is True
    assert (maker.width, maker.height, maker.c) == (7, 5, 2)


def _answer(maker, options):
    """`show_dialog` under a macro options string, with the eight fields already parsed."""
    macro.set_options(options)
    threading.current_thread().name = "Run$_test_hyper_stack_maker"
    try:
        maker.type, maker.mode = "8-bit", "Color"
        maker.width, maker.height = 400, 300
        maker.c, maker.z, maker.t = 3, 4, 5
        maker.label = True
        return maker.show_dialog()
    finally:
        macro.set_options(None)


def test_the_display_mode_word_decides_the_composite_the_door_wraps():
    """`:39-44` appends a word and `IJ.createImage` reads two of the three back out.

    `Color` is the default and the one the door reaches by **falling through**
    (`IJ.java:2342-2346`), so the word is appended and never read — which is why the cell's
    image comes back a composite in `COLOR` mode without the string ever saying so.
    """
    imp = _driven(NEW)
    assert imp.composite is True, "channels>1 and bitDepth!=24, IJ.java:2347-2348"
    assert imp.display_mode == 2, "IJ.COLOR, the door's default rather than the word's"
    assert imp.open_as_hyperstack is True


# ---------------------------------------------------------------------------
# §6. The registry, and the three doors onto this class
# ---------------------------------------------------------------------------

def test_both_labels_are_declared_built_and_carry_no_argument():
    """`IJ_Props.txt:26` and `:185` — a bare class name each, so `run`'s `arg` is empty.

    Two rows in two submenus is what made this a class ticket rather than two submenu ones
    (ADR 0014's unit), and it is also why `MENU_ROWS` has two labels and one value.
    """
    assert set(hyper_stack_maker.MENU_ROWS) == {NEW, HYPERSTACKS}
    assert set(hyper_stack_maker.MENU_ROWS.values()) == {""}
    assert hyper_stack_maker.BUILT_LABELS == tuple(hyper_stack_maker.MENU_ROWS)
    assert not hasattr(hyper_stack_maker, "MENU_GAPS"), (
        "neither row refuses; the arm that does is a checkbox and not a label")


@pytest.mark.parametrize("label", [NEW, HYPERSTACKS])
def test_a_click_on_either_row_reaches_this_class(label):
    """`executer.run`, which is the door a menu click uses — and the survey calls it built."""
    assert cs.is_built(executer.COMMANDS[label][0], label)
    shown = []
    image_plus.show_listener = shown.append
    threading.current_thread().name = "Run$_test_hyper_stack_maker"
    macro.set_options("path=x")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    assert len(shown) == 1 and shown[0].stack_size() == 60


def test_the_alt_arm_of_file_new_image_is_the_third_door():
    """`Commands.java:19-20`, which sends a **different label** to this class.

    `IJ.alt_key_down()` is false for every PyFiji gesture, so the arm is unreachable from a
    click; it is transcribed because dropping ij1's fork would make one row look like two
    classes. `tests/test_new_image.py` drives it from the other side.
    """
    assert "Hyperstack..." not in commands.MENU_ROWS
    assert commands.MENU_ROWS["Image..."] == "new"


def test_the_window_manager_flag_is_armed_before_the_show():
    """`:46-47`, and the order is the whole of it.

    `checkForDuplicateName` is a one-shot cleared by the next image added
    (`WindowManager.java:319-326`), so arming it *after* `show()` would spend it on somebody
    else's window. The listener here adds no window, which is why the flag is still set.
    """
    WindowManager.check_for_duplicate_name = False
    _driven(NEW)
    assert WindowManager.check_for_duplicate_name is True
