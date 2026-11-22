"""Three rows, two menus, one observable — #154, and the ADR 0007 term it turns on.

`Make Binary`, `Convert to Mask` and `Apply LUT` all end up in `ij.plugin.Thresholder`, which
[#146](https://github.com/aseeber/PyFiji/issues/146) found by deriving `Apply LUT`'s two
recorded cells rather than by reading `LutApplier`. Six cells, five of them byte-identical, and
the sixth is the one this file exists for.

**`img.thr` on the four `Apply LUT`/`Make Binary` cells is the discriminator, and it is
asserted with a positive control.** `Apply LUT` reads `none` on specimen A and `255-255` on
specimen B; `Make Binary` reads `255-255` on both. The only difference between A and B is which
object `PlugInFilterRunner` is still holding when it calls `resetBinaryThreshold` at `:122-123`
— and PyFiji has no such object, because `ImagePlus.processor()` builds a fresh frozen `Plane`
every call. What stands in for the aliasing is
`plugin_filter_runner.resets_binary_threshold`'s plane-store identity, and
`test_hardcoding_either_answer_breaks_exactly_one_cell` is what says the rule is load-bearing:
hardcode `True` and specimen B fails, hardcode `False` and specimen A fails, and **no constant
satisfies both**. Without that, the guard could be replaced by either literal and five of the
six cells would still pass.

WHAT THE CELLS CANNOT SEE, AND WHAT IS ASSERTED INSTEAD
======================================================
The reference ran every row under macro options, so all six cells are the **macro** arm of
[#144](https://github.com/aseeber/PyFiji/issues/144)'s fork: the *Convert Stack to Binary*
dialog was disposed unshown, its two choices answered `Default` and every one of its five
checkboxes read `false`. So no cell here is evidence for a click, and three things follow that
are asserted at the fixture tier rather than against the reference:

* the dialog is really built and really read back, in ij1's own field order (§4);
* `Prefs.blackBackground` is **false for the length of the conversion** on an install where it
  is true, because `:100` assigns it from that fifth checkbox and `:139` puts it back — which
  is what decides the recorded LUT digest;
* the `Calculate threshold for each image` checkbox is *ticked* by default for a click and
  refuses (`convert_stack_to_binary`), so the click path is not merely unmeasured here, it is
  partly unbuilt, and the refusal says so by name.

THE `undo` DIFFERENCE IS A FINDING AND IS ASSERTED AS ONE
========================================================
`Make Binary`'s cells carry `undo=0` and `Apply LUT`'s carry no `undo` term at all. Both did
the same work; the difference is the door. `Thresholder` is a plain `PlugIn` and
`Thresholder.java:123`'s `Undo.reset()` is the last word, so the slot ends empty;
`LutApplier` is a `PlugInFilter`, so `PlugInFilterRunner:116-118` re-arms `FILTER` and the slot
ends where the precondition left it. `test_the_undo_slot_ends_differently_through_the_two_doors`
asserts the *live* slot on both paths, not only the absence of a key — an absent key is
satisfied by a row that does nothing.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (auto_thresholder, executer, image_plus, image_processor,   # noqa: E402
                        image_stack, lut, lut_applier, macro, prefs, plugin_filter,
                        plugin_filter_runner, stack_processor, thresholder, undo)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import (COLOR_RGB, GRAY8, GRAY16, NO_THRESHOLD,   # noqa: E402
                                   ImagePlus)
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

ROWS = {r["label"]: r for r in cs.effects()}

#: The three rows and the class each label names, which is not the class that does the work
#: for the third of them — `CONTEXT.md`'s hundred-and-thirtieth caution.
TRIO = (("Make Binary", thresholder.Thresholder, ""),
        ("Convert to Mask", thresholder.Thresholder, "mask"),
        ("Apply LUT", lut_applier.LutApplier, ""))

#: `ij/plugin/Thresholder.java` and `ij/plugin/filter/LutApplier.java`, read back so that the
#: arms this module refuses are compared against ij1's own method list rather than against a
#: list typed into a test. See `test_every_method_of_the_java_class_is_built_or_refused`.
JAVA_DIR = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
            / "ImageJ-1.54p" / "ij")
THRESHOLDER_JAVA = (JAVA_DIR / "plugin" / "Thresholder.java").read_text(encoding="utf-8")
LUT_APPLIER_JAVA = (JAVA_DIR / "plugin" / "filter"
                    / "LutApplier.java").read_text(encoding="utf-8")

#: The reference's own options string (`command-effects-env.tsv`'s *options string* row), which
#: is what puts PyFiji in the state the cells were recorded in: `Macro.getOptions()` non-null
#: and `IJ.isMacro()` true. **It has to mention neither `thresholded` nor `remaining`**, or
#: `applyThreshold:169`'s `modernMacro` goes false and the legacy dialog is reached instead.
MACRO_OPTIONS = "path=<tmp>/o.tif"


#: `Thresholder.java:32-36`'s five statics, by name here so the fixture can put them back.
STATICS = ("_static_method", "_static_background", "_static_use_local",
           "_static_list_thresholds", "_static_create_stack")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus every process-wide static this class writes.

    Two of them, and both are Java statics rather than test hygiene:

    * **`Prefs.blackBackground`** — `convert_stack` brackets it at `:100`/`:139`, and a run that
      *refused* in between leaves it clear for every later test. Not hypothetical: half this
      file's tests are refusals taken mid-conversion.
    * **the five dialog statics** (`:32-36`) — written by `:107-112` under `!IJ.isMacro()`, which
      is **every test here that calls `convert_stack` directly**, because `macro.set_options`
      sets the options string and only `executer.run` sets `macroRunning`. So a test that drives
      the dialog is on the *click* side of #144's fork whether it meant to be or not, and it
      moves `_static_use_local` for whoever runs next. That is ij1's own behaviour and the
      reason `is_macro` and `macro_running` are two methods; here it is one saved tuple.
    """
    saved = {name: getattr(thresholder, name) for name in STATICS}
    yield
    macro.set_options(None)
    prefs.reset()
    for name, value in saved.items():
        setattr(thresholder, name, value)


@pytest.fixture
def ran(request, tmp_path):
    """The precondition for one specimen, the reference's own options, then the row.

    Returns the specimen letter. `(label, which)` through `request.param`, so a test asking for
    all six cells gets six independent runs — the precondition is stateful and ADR 0014
    re-establishes it between rows.
    """
    label, which = request.param
    cs.precondition(which, tmp_path / which)
    macro.set_options(MACRO_OPTIONS)
    executer.run(label)
    return which


def staged(which, directory):
    """The precondition and the options, with no row run yet."""
    cs.precondition(which, directory)
    macro.set_options(MACRO_OPTIONS)


# ---------------------------------------------------------------------------
# 1. The three rows, and all six of their whole cells
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("label, klass, arg", TRIO)
def test_each_row_is_registered_to_its_own_module_and_runs(label, klass, arg):
    """Each label names *its* class, and `is_built` agrees that a click reaches something.

    Two modules for three rows, because a module declares the rows whose label names its own
    class (`executer.ROW_DECLARATIONS`). That the third then hands its work to the first is
    #146's finding, and keeping the declarations apart is what makes it visible.
    """
    factory, registered_arg = executer.COMMANDS[label]
    assert (factory, registered_arg) == (klass, arg)
    assert cs.is_built(factory, label)
    assert label not in executer.MECHANISM_GAPS


@pytest.mark.parametrize("ran", [(label, which) for label, _, _ in TRIO
                                for which in ("a", "b")],
                         indirect=True, ids=lambda p: f"{p[0]}-{p[1]}")
def test_the_whole_cell_matches_fijis_own(ran, request):
    """**The ticket.** Six cells, each compared as one string in the reference's own order.

    `after_a`/`after_b` rather than `obs_a`/`obs_b`, for the reason
    `tests/test_bat_cochlea_volume.py` gives: the `obs` columns are the readable diff and the
    after-side is what the tier compares.

    `observable` raises `Unmeasured` for a key it cannot produce rather than dropping it, so a
    re-measured cell that grew a key fails here instead of being asserted 7/8.
    """
    label = request.node.callspec.params["ran"][0]
    cell = ROWS[label]["after_a" if ran == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert cs.observable(keys) == cell


def test_the_three_rows_are_one_observable_which_is_fijis_property_not_ours():
    """Read off the reference and never derived from PyFiji — ADR 0014's rule.

    **Six cells, and the shape of their agreement is exactly this**, which the first draft of
    this test got wrong in the direction that flatters the ticket:

    * `Make Binary` and `Convert to Mask` are the **same cell as each other on each specimen** —
      two strings, four cells. They are *not* the same across specimens, and could not be: the
      pixel digest is the specimen's own (`cc4c2a1e` against `63eccad7`).
    * `Apply LUT` differs from both by the missing `undo` term on **both** specimens, and by
      `img.thr` on specimen A alone.

    So the ticket's *"one observable"* is a claim about the three **rows**, not about the six
    strings, and this is where the difference is pinned. Asserted so that a re-probe recording
    something else demands a re-read rather than silently weakening every comparison above.
    """
    binary = ROWS["Make Binary"]
    mask = ROWS["Convert to Mask"]
    applied = ROWS["Apply LUT"]
    # `Convert to Mask` is `Make Binary`, per specimen: the `mask` argument changes nothing on a
    # stack, because `convertStack` clears `showLegacyDialog` at `:54` and `applyThreshold:202`
    # sets `convertToMask` itself.
    assert binary["after_a"] == mask["after_a"]
    assert binary["after_b"] == mask["after_b"]
    assert binary["after_a"] != binary["after_b"], "different specimens, different pixels"
    # All three are specimen-dependent by the reference's own measurement, and the first two are
    # *invariant in fact* — which is the shape ADR 0014's tier column cannot express, because
    # the tier is measured per row and these two rows agree across specimens while a third row
    # of the same class does not.
    for row in (binary, mask, applied):
        assert row["tier"] == "specimen-dependent"
        assert row["outcome_a"] == row["outcome_b"] == "OK"
    # And `Apply LUT` differs from `Make Binary` in exactly two ways: no `undo` term, and
    # `img.thr` on specimen A. Derived from the cells rather than typed, so this is the
    # difference being *measured* and not a restatement of it.
    binary_terms = dict(cs.cell_keys(binary["after_a"]))
    applied_terms = dict(cs.cell_keys(applied["after_a"]))
    assert set(binary_terms) - set(applied_terms) == {"undo"}
    assert {k for k in applied_terms if applied_terms[k] != binary_terms.get(k)} == {"img.thr"}
    assert applied_terms["img.thr"] == "none" and binary_terms["img.thr"] == "255-255"
    # And on specimen B the only difference left is the `undo` term, which is the two-doors
    # finding standing alone: same value, same call, and this time the reset does not land.
    applied_b = dict(cs.cell_keys(applied["after_b"]))
    binary_b = dict(cs.cell_keys(binary["after_b"]))
    assert applied_b["img.thr"] == binary_b["img.thr"] == "255-255"
    assert set(binary_b) - set(applied_b) == {"undo"}
    assert all(applied_b[k] == binary_b[k] for k in applied_b)


# ---------------------------------------------------------------------------
# 2. The discriminator, and the control that makes it evidence
# ---------------------------------------------------------------------------

def _apply_lut_cell_matches(which, tmp_path):
    """Run `Apply LUT` on one specimen and say whether its whole cell matches."""
    staged(which, tmp_path / which)
    executer.run("Apply LUT")
    cell = ROWS["Apply LUT"]["after_a" if which == "a" else "after_b"]
    return cs.observable([k for k, _ in cs.cell_keys(cell)]) == cell


def test_hardcoding_either_answer_breaks_exactly_one_cell(tmp_path, monkeypatch):
    """**The positive control for the ADR 0007 answer, and the whole of its evidence.**

    `resets_binary_threshold` is a rule standing in for an object identity PyFiji does not have.
    A rule that could be replaced by a constant would be decoration, and five of the six cells
    above would not notice. So both constants are tried:

    * always reset — specimen A still matches (`img.thr=none`) and **B fails**;
    * never reset — **A fails** and B matches (`img.thr=255-255`).

    Fiji recorded one of each, so no constant satisfies both and the plane-store test is doing
    real work. This is the discriminator #154's first acceptance criterion asks for, stated as a
    property of the *predicate* rather than of the two cells.
    """
    monkeypatch.setattr(plugin_filter_runner, "resets_binary_threshold",
                        lambda *args: True)
    assert _apply_lut_cell_matches("a", tmp_path / "always")
    assert not _apply_lut_cell_matches("b", tmp_path / "always")
    monkeypatch.setattr(plugin_filter_runner, "resets_binary_threshold",
                        lambda *args: False)
    assert not _apply_lut_cell_matches("a", tmp_path / "never")
    assert _apply_lut_cell_matches("b", tmp_path / "never")


def test_the_reset_predicate_reads_both_flags_and_the_plane_store():
    """`resets_binary_threshold`, driven at all four inputs the six cells cannot reach.

    The reference has one row on each side of the plane-store test and **none** on either flag:
    no built filter sets `NO_CHANGES` or `KEEP_THRESHOLD` and also thresholds. So the flags are
    asserted here, against the two constants `PlugInFilter` declares them as.
    """
    imp = ImagePlus("t", np.zeros((4, 4), np.uint8))
    store = imp.planes
    assert plugin_filter_runner.resets_binary_threshold(0, store, imp)
    # The store swapped — which is what `setStack`/`setProcessor` do and what
    # `Thresholder.applyShortOrFloatThreshold:317` does to specimen B.
    imp.set_processor(None, np.zeros((4, 4), np.uint8))
    assert imp.planes is not store
    assert not plugin_filter_runner.resets_binary_threshold(0, store, imp)
    assert plugin_filter_runner.resets_binary_threshold(0, imp.planes, imp)
    # And either flag alone declines, whatever the store says.
    for flag in (plugin_filter.NO_CHANGES, plugin_filter.KEEP_THRESHOLD):
        assert not plugin_filter_runner.resets_binary_threshold(flag, imp.planes, imp)


def test_reset_binary_threshold_needs_both_of_its_terms():
    """`ImageProcessor.resetBinaryThreshold`'s `min==max && NO_LUT_UPDATE`, term by term.

    Each term has a case that only it covers, and neither is reachable from the six cells:

    * `min==max` false — a user's ordinary `51-199` survives, which is the state
      `applyThreshold:154` is called in and declines;
    * `NO_LUT_UPDATE` false — a **fresh** image, whose pair is `NO_THRESHOLD`/`NO_THRESHOLD` and
      therefore *equal*. Java's `int` default is 0, which is `RED_LUT`, so that case is saved by
      the second term alone. Drop it and every image would lose a threshold it never had, which
      is invisible — hence a test.
    """
    imp = ImagePlus("t", np.zeros((4, 4), np.uint8))
    assert imp.min_threshold == imp.max_threshold == NO_THRESHOLD
    assert imp.lut_update_mode == image_processor.RED_LUT

    # **The `NO_LUT_UPDATE` term needs a state where the two thresholds are equal and the mode
    # is not, and the fresh image above is not that test**: its pair is already `NO_THRESHOLD`,
    # so resetting it and not resetting it look the same. That is what a mutation found — the
    # obvious assertion here was vacuous.
    #
    # The state that discriminates is a *visible* degenerate threshold, `setThreshold(100, 100,
    # RED_LUT)`, which is a real ij1 state and whose painting arm `set_threshold` refuses. So
    # the fields are set directly, which is the one place in this file that is right: the
    # question is what `resetBinaryThreshold` does about a state, not how the state arrived.
    imp.min_threshold = imp.max_threshold = 100.0
    imp.lut_update_mode = image_processor.RED_LUT
    imp.reset_binary_threshold()
    assert imp.is_threshold(), "equal, but painted — so it is a threshold a user can see"
    assert (imp.min_threshold, imp.max_threshold) == (100.0, 100.0)

    imp.set_threshold(51, 199, image_processor.NO_LUT_UPDATE)
    imp.reset_binary_threshold()
    assert (imp.min_threshold, imp.max_threshold) == (51.0, 199.0), "min != max, so it stands"

    imp.set_threshold(255, 255, image_processor.NO_LUT_UPDATE)
    assert imp.is_threshold()
    imp.reset_binary_threshold()
    assert not imp.is_threshold(), "the invisible mask threshold, removed"


def test_set_threshold_carries_the_lut_update_mode_and_paints_on_the_three_other_modes():
    """`setThreshold`'s three assignments, its `NO_THRESHOLD` shortcut, and the RGB return.

    > **This test asserted a refusal until [#555](https://github.com/aseeber/PyFiji/issues/555).**
    > The three painting modes build a second palette and install it, which #154 filed as the
    > threshold *display* layer and *"a mechanism of its own"*. It is, and
    > `Image ▸ Adjust ▸ Threshold...` passes `lutColor` on every path — so the mechanism was
    > the whole row and the refusal had to go. What is asserted instead is the palette, which
    > is the thing the refusal was standing in for.
    """
    imp = ImagePlus("t", np.zeros((4, 4), np.uint8))
    imp.set_threshold(10, 20, image_processor.NO_LUT_UPDATE)
    assert (imp.min_threshold, imp.max_threshold) == (10.0, 20.0)
    assert imp.lut_update_mode == image_processor.NO_LUT_UPDATE
    # `:521-522` — `NO_LUT_UPDATE` returns before the fork, which is what leaves an 8-bit
    # image's `baseCM` null and makes `ThresholdAdjuster:452` answer false for it.
    assert imp.base_color_model is None
    assert imp.current_color_model() is imp.get_color_model()
    # `:517-520` — a `NO_THRESHOLD` minimum resets instead of recording, and it records the
    # mode first, so the field is left at whatever the caller asked for.
    imp.set_threshold(NO_THRESHOLD, 20, image_processor.NO_LUT_UPDATE)
    assert not imp.is_threshold()
    # `:533-544` — `RED_LUT` paints the band red and copies the rest through, and `:526`'s
    # `baseCM = cm` is what `getColorModel` then answers with.
    before = imp.color_model
    imp.set_threshold(10, 20, image_processor.RED_LUT)
    assert imp.base_color_model is before
    assert imp.get_color_model() is before
    assert imp.current_color_model() is not before
    painted = imp.color_model.palette
    assert [tuple(int(v) for v in painted[i]) for i in (9, 10, 20, 21)] == [
        (9, 9, 9), (255, 0, 0), (255, 0, 0), (21, 21, 21)], "inclusive at both ends"
    # `:598-602` — and `resetThreshold` puts the base back, which is the half that had no
    # counterpart while the painting refused.
    imp.reset_threshold()
    assert imp.base_color_model is None
    assert imp.color_model is before
    # `:559-577` — `OVER_UNDER` keeps the band and paints the two tails from the statics.
    imp.set_threshold(10, 20, image_processor.OVER_UNDER_LUT)
    painted = imp.color_model.palette
    assert tuple(int(v) for v in painted[0]) == image_plus.UNDER_COLOR
    assert tuple(int(v) for v in painted[15]) == (15, 15, 15)
    assert tuple(int(v) for v in painted[255]) == image_plus.OVER_COLOR
    imp.reset_threshold()
    # `:511-512` — a `ColorProcessor` silently declines, so an RGB image keeps what it had.
    rgb = ImagePlus("rgb", np.zeros((4, 4), np.uint32), image_type=COLOR_RGB)
    rgb.set_threshold(10, 20, image_processor.NO_LUT_UPDATE)
    assert not rgb.is_threshold(), "ij1 returns before the assignments for an RGB image"


# ---------------------------------------------------------------------------
# 3. The undo difference, and the two doors
# ---------------------------------------------------------------------------

def test_the_undo_slot_ends_differently_through_the_two_doors(tmp_path):
    """The two-doors finding, asserted on the **live slot** rather than on an absent key.

    `Make Binary` is a `PlugIn`: `Thresholder.java:123`'s `Undo.reset()` is the last word and
    the slot ends empty. `Apply LUT` is a `PlugInFilter`, so `PlugInFilterRunner:116-118`
    re-arms `FILTER` after the same `Undo.reset()` ran — and the cell has no `undo` term because
    the slot ends where the precondition left it, not because nothing touched it.

    Asserted live because *"the cell has no undo key"* is satisfied by a row that does nothing
    at all, which is the twenty-ninth caution's shape.
    """
    staged("a", tmp_path / "binary")
    assert undo.Undo.what == undo.FILTER, "the precondition arms the slot"
    executer.run("Make Binary")
    assert undo.Undo.what == undo.NOTHING, "Thresholder empties it and nothing puts it back"

    staged("a", tmp_path / "applied")
    assert undo.Undo.what == undo.FILTER
    executer.run("Apply LUT")
    assert undo.Undo.what == undo.FILTER, "the runner re-armed it at :116-118"


def test_apply_lut_reaches_thresholder_and_returns_no_pixels(tmp_path):
    """`LutApplier.apply:28-32` — the whole of the measured method, and the runner's exemption.

    Two things at once, because they are one fact: the row's work is another class's, and that
    is why `run` returns `None` while `NO_CHANGES` is clear. `changes_the_image_itself` is the
    declaration that makes the runner's contract check skip it, and a filter without it raises.
    """
    assert lut_applier.LutApplier.changes_the_image_itself is True
    filter_ = lut_applier.LutApplier()
    flags = filter_.setup("", None)
    assert flags == (plugin_filter.DOES_8G + plugin_filter.DOES_8C
                     + plugin_filter.DOES_16 + plugin_filter.DOES_RGB)
    for absent in (plugin_filter.DOES_32, plugin_filter.DOES_STACKS,
                   plugin_filter.NO_CHANGES, plugin_filter.KEEP_THRESHOLD,
                   plugin_filter.SUPPORTS_MASKING):
        assert not flags & absent
    # And the row really does go through the runner, which is what `is_filter` decides.
    assert executer.is_filter(lut_applier.LutApplier())
    staged("a", tmp_path / "a")
    imp = WindowManager.current_image
    lut_applier.LutApplier().apply(imp, imp.processor())
    assert not imp.is_threshold() or imp.min_threshold == 255.0, (
        "Thresholder ran: either the mask threshold is set, or a later reset cleared it")
    assert imp.bit_depth() == 8 and imp.roi is None


# ---------------------------------------------------------------------------
# 4. What only a click reaches — the fixture tier
# ---------------------------------------------------------------------------

def test_the_dialog_is_ij1s_own_seven_fields_in_ij1s_order(tmp_path):
    """*Convert Stack to Binary*: two choices, five checkboxes, read back in order.

    Under macro options ij1 disposes the dialog unshown and every `getNext*` reads the options
    string by the field's **label** — so field order and label text are load-bearing, and this
    is the assertion that says PyFiji builds the same seven. Driven by handing the dialog an
    option that names one field: `list=` is the fifth checkbox's own label, and a `true` there
    has to arrive at `list_thresholds` and nowhere else.
    """
    staged("a", tmp_path / "a")
    macro.set_options("path=x/o.tif list")
    instance = thresholder.Thresholder()
    instance.convert_stack(WindowManager.current_image)
    assert instance.list_thresholds is True, "the `list` flag reached the fifth checkbox"
    assert instance.use_local is False and instance.create_stack is False
    assert instance.method == "Default" and instance.background == "Default"
    # And the labels are ij1's, read off the Java rather than retyped here.
    for label in ("Calculate threshold for each image", "Only convert current image",
                  "Black background (of binary masks)", "List thresholds",
                  "Create new stack"):
        assert f'addCheckbox("{label}"' in THRESHOLDER_JAVA
    assert 'new GenericDialog("Convert Stack to Binary")' in THRESHOLDER_JAVA


def test_black_background_is_false_for_the_length_of_the_conversion_and_restored(tmp_path):
    """`:100` and `:139` — the bracket that decides the recorded LUT digest.

    On the team's install the bit is **set**, so `prefs.black_background()` is true before and
    after. Inside the conversion it is false, because `getNextBoolean` discards a checkbox's
    default under macro options (#144) — and that is the whole reason `applyThreshold:246` takes
    its inverting arm and the cells record `256:6791bece`.

    Asserted from both ends: the bracket restores, and the arm it decides is the one that ran.
    """
    staged("a", tmp_path / "a")
    prefs.set_black_background(True)
    executer.run("Make Binary")
    assert prefs.black_background() is True, ":139 put the caller's value back"
    imp = WindowManager.current_image
    # The inverting ramp, which is what a *false* blackBackground produces. Compared against
    # `lut.inverting()` rather than against the recorded digest, so this test says which arm ran
    # where the cell comparison says only that the bytes are right.
    assert np.array_equal(imp.luts[0].palette, lut.inverting().palette)
    assert imp.is_inverted_lut()


def test_the_skip_argument_is_what_lets_apply_lut_work_on_a_single_image(tmp_path):
    """`LutApplier.java:30`'s `"skip"`, and why it is not the same as `""`.

    On a **stack** the three arguments are one behaviour, because `convertStack` clears
    `show_legacy_dialog` at `:54` — so no reference cell can tell `"skip"` from `""`. On a
    single image nothing clears it, and the two part company: `""` reaches the legacy *Make
    Binary* dialog and refuses, `"skip"` clears the flag at `:43` and runs.

    So this is the test that gives that argument an observable, and it is the reason
    `LutApplier` passes a string at all rather than calling `Thresholder` bare. **Driven through
    `LutApplier.apply` and not through `Thresholder.run`**, because the argument being asserted
    is the one `LutApplier.java:30` writes — a mutation pass is what said so: mutating the
    string inside `apply` survived a test that called `Thresholder` directly.
    """
    cs.precondition("a", tmp_path / "a")
    macro.set_options(None)
    single = ImagePlus("one", np.arange(64, dtype=np.uint8).reshape(8, 8))
    single.set_threshold(10, 40, image_processor.NO_LUT_UPDATE)
    single.show()
    WindowManager.set_current_image(single)
    # The bare argument, for contrast: the legacy dialog, refused.
    with pytest.raises(NotTranscribed, match="legacy `Make Binary` dialog"):
        thresholder.Thresholder().run("")
    # And the row's own door, which passes `"skip"`.
    lut_applier.LutApplier().apply(single, single.processor())
    assert single.min_threshold == 255.0, "`skip` runs where `` refuses"
    assert set(np.unique(single.plane())) <= {0, 255}


def test_a_second_conversion_clears_the_first_mask_threshold(tmp_path):
    """`applyThreshold:154` — ij1's own comment, and the only path that reaches it.

        ip.resetBinaryThreshold();  // remove any invisible threshold set by Make Binary
                                    // or Convert to Mask

    A real threshold has `min != max`, so on both of the reference's specimens this call
    declines — which means **no cell here is evidence for it**. What reaches it is a *second*
    `Make Binary` on an image the first one already masked: `255-255` with `NO_LUT_UPDATE` is
    exactly the state `reset_binary_threshold` is for.

    **And what the second run then does is refuse**, which is the observable this test uses and
    is a better witness than any pixel. Clearing the mask threshold leaves the image with *no*
    threshold, so `:163`'s `autoThreshold` goes true and `applyThreshold` reaches the
    `AutoThresholder` arm PyFiji has not built. With `:154` removed, the threshold would still
    read `255-255`, `autoThreshold` would stay false, and the second run would quietly rebuild
    a table from a degenerate range instead — no exception, and a mask collapsed onto whichever
    pixels are already 255. So the refusal is the proof the line ran.
    """
    staged("a", tmp_path / "a")
    executer.run("Make Binary")
    imp = WindowManager.current_image
    assert (imp.min_threshold, imp.max_threshold) == (255.0, 255.0)
    before = imp.planes.array.copy()
    with pytest.raises(NotTranscribed, match="autoThreshold"):
        thresholder.Thresholder().run("")
    assert not imp.is_threshold(), ":154 cleared the invisible mask threshold"
    assert np.array_equal(imp.planes.array, before), "and the refusal changed no pixel"
    assert not imp.locked, "the refusal unlocks on the way out"


def test_a_click_on_a_single_image_reaches_the_legacy_dialog_and_refuses(tmp_path):
    """`applyThreshold:174-200`, the arm no cell can see and `Make Binary` alone can reach.

    A click (no macro options) on a **one-slice** image skips `convert_stack` entirely, so
    `show_legacy_dialog` is still true and ij1 shows *Make Binary*'s three checkboxes — then
    resolves the toolbar's two colours by drawing pixel (0,0) and reading it back. Refused by
    name, and the refusal is what makes `BUILT_LABELS` honest: `is_built` is per label and
    cannot say *"built except on a single image"*.

    `Convert to Mask` on the same image runs, because `:43` clears the flag for `mask`.
    """
    cs.precondition("a", tmp_path / "a")
    macro.set_options(None)
    single = ImagePlus("one", np.arange(64, dtype=np.uint8).reshape(8, 8))
    single.set_threshold(10, 40, image_processor.NO_LUT_UPDATE)
    single.show()
    WindowManager.set_current_image(single)
    with pytest.raises(NotTranscribed, match="legacy `Make Binary` dialog"):
        thresholder.Thresholder().run("")
    assert not single.locked, "the refusal unlocks first, so the image is not left held"
    # The same image through the `mask` argument, which clears `show_legacy_dialog` at :43.
    thresholder.Thresholder().run("mask")
    assert single.min_threshold == 255.0 and single.max_threshold == 255.0
    assert undo.Undo.what == undo.TRANSFORM, "run:46, the single-image arm's own Undo.setup"


# ---------------------------------------------------------------------------
# 5. Every arm is built or refuses by name, and the count is pinned
# ---------------------------------------------------------------------------

#: The arms `thresholder` refuses, and the ij1 method or block each one is. Pinned as a set
#: rather than counted, because a *number* would survive one refusal being replaced by another.
REFUSED = {
    "convert_stack_to_binary": "convertStackToBinary",
    "update_color_thresholded_image": "updateColorThresholdedImage",
    "convert_to_byte": "convertToByte",
    "create_mask": "createMask",
    "auto_threshold_of": "autoThreshold",
    "item_state_changed": "itemStateChanged",
    "update_threshold": "updateThreshold",
}


def test_every_refused_arm_of_thresholder_raises_and_names_its_java_method(tmp_path):
    """Seven methods, each refusing with its own ij1 name and line range in the message.

    ADR 0018's rule is that a row says *why*, and the unit is the arm. So each refusal is
    called and its message checked for the Java method it stands for — a refusal whose message
    named the wrong method would be worse than none, because it would send the next ticket to
    the wrong file.
    """
    cs.precondition("a", tmp_path / "a")
    imp = WindowManager.current_image
    instance = thresholder.Thresholder()
    instance.imp = imp                      # so `item_state_changed` passes its own :448 guard
    calls = {
        "convert_stack_to_binary": lambda: instance.convert_stack_to_binary(imp),
        "update_color_thresholded_image":
            lambda: instance.update_color_thresholded_image(imp),
        "convert_to_byte": lambda: instance.convert_to_byte(imp),
        "create_mask": lambda: thresholder.Thresholder.create_mask(imp),
        "auto_threshold_of": lambda: instance.auto_threshold_of(imp.processor()),
        "item_state_changed": lambda: instance.item_state_changed(0, "Huang"),
        "update_threshold": lambda: instance.update_threshold(imp),
    }
    assert set(calls) == set(REFUSED), "every refusal is exercised, none is only declared"
    for name, call in calls.items():
        with pytest.raises(NotTranscribed) as raised:
            call()
        assert REFUSED[name] in str(raised.value), name
        # And the method really is ij1's, so a renamed refusal cannot drift away from the source.
        assert f"{REFUSED[name]}(" in THRESHOLDER_JAVA, name


def test_item_state_changed_keeps_ij1s_null_guard_before_refusing():
    """`:448-449` — the listener fires after `:89` cleared the field, and ij1 returns.

    Transcribed *in front of* the refusal so that a reader sees the refusal is about the work
    and not about the wiring. Its own case, because a refusal that raised first would make
    ij1's guard unreachable and nothing would say so.
    """
    instance = thresholder.Thresholder()
    assert instance.imp is None
    assert instance.item_state_changed(0, "Huang") is None


def test_lut_applier_refuses_the_seventy_lines_no_reference_row_reaches(tmp_path):
    """`LutApplier:33-102` and `:109-128`, refused in ij1's own statement order.

    Three refusals cover the eight parts named in the module docstring, and each is reached by
    an image that gets *past* `:28` — which needs a thresholdless image, so this is also the
    only test here that exercises the `else` of the row's one live branch.
    """
    cs.precondition("a", tmp_path / "a")
    imp = WindowManager.current_image
    imp.reset_threshold()                   # past `:28`, into the 70 lines
    imp.luts[0].min, imp.luts[0].max = 10.0, 200.0        # past the display-range gate
    # B4-4 built `apply`'s 8/16-bit table (`:55-102`); under macro options (avoiding the
    # interactive "Process Stack?" dialog) this arm completes and resets display range (`:101`).
    macro.set_options(MACRO_OPTIONS)
    lut_applier.LutApplier().apply(imp, imp.processor())
    macro.set_options(None)
    assert imp.display_range() == (0.0, 255.0)
    # The RGB arm, which needs an RGB image to reach at all.
    rgb = ImagePlus("rgb", np.zeros((4, 4), np.uint32), image_type=COLOR_RGB)
    rgb.luts[0].min, rgb.luts[0].max = 10.0, 200.0
    with pytest.raises(NotTranscribed, match="COLOR_RGB arm"):
        lut_applier.LutApplier().apply(rgb, rgb.processor())
    for method in ("applyRGBStack", "resetContrastAdjuster"):
        assert f"{method}(" in LUT_APPLIER_JAVA
    # `applyRGBStack` is named by the refusal as **built**, not as owed: #194. The arm
    # `:43-54` still refuses is the two statements that run after either branch.
    with pytest.raises(NotTranscribed) as raised:
        lut_applier.LutApplier().apply(rgb, rgb.processor())
    assert "`apply_rgb_stack` and is built" in str(raised.value)
    assert "caSnapshot" in str(raised.value), "which is what it does still wait on"


def _rgb_stack():
    """A three-slice RGB stack whose slices **disagree**, current slice 2.

    They disagree on purpose: `applyRGBStack:120` skips the current slice, and a loop that
    did not would be indistinguishable on a stack of identical planes.
    """
    volume = np.zeros((3, 2, 2), np.uint32)
    for z in range(3):
        volume[z] = 0xFF000000 | (0x101010 * (z + 1))
    imp = ImagePlus("rgb3", volume, image_type=COLOR_RGB)
    imp.set_slice(2)
    return imp


def _slices(imp):
    """Every plane, by flat index, leaving the current slice where it was found."""
    keep = imp.current_slice
    try:
        return [(imp.set_slice(i), imp.plane().copy())[1]
                for i in range(1, imp.stack_size() + 1)]
    finally:
        imp.set_slice(keep)


def test_apply_rgb_stack_asks_once_and_then_moves_every_slice_but_the_current():
    """`applyRGBStack`, `:109-128` — built by
    [#194](https://github.com/aseeber/PyFiji/issues/194), and **the loop is the assertion**.

    It refused before that ticket, for *"the modal message-box host"* — and there was no
    such host to wait for: `IJ.showMessageWithCancel` is four lines over a `GenericDialog`
    ([#167](https://github.com/aseeber/PyFiji/issues/167)) and the per-slice half is
    `color_processor.set_min_and_max`, which this repo already had.

    Three properties, and each needs a different part of the loop to be right:

    * `i!=current` (`:120`) — the slice the user is on keeps its pixels, because ij1's
      caller has already applied the range to it.
    * the range lands on the **front plane only** each pass, which is
      `color_processor.set_min_and_max`'s #91 rule and the whole reason `setSlice` (`:121`)
      is inside the loop rather than before it.
    * `imp.setSlice(current)` (`:127`) puts the image back where it was found.

    The progress fractions are `(double)i/n` (`:124`) and the current slice is skipped, so
    the list witnesses the loop's *shape* and not only its length.
    """
    imp = _rgb_stack()
    before = _slices(imp)

    applier = lut_applier.LutApplier()
    applier.min, applier.max = 10, 200

    asked = []
    real = IJ.show_message_with_cancel
    IJ.show_message_with_cancel = lambda title, message: (
        asked.append((title, message)) or True)
    IJ.progress.clear()
    try:
        applier.apply_rgb_stack(imp)
    finally:
        IJ.show_message_with_cancel = real

    # `:112-115` — asked once, with ij1's own title and ij1's own message, `n` and all.
    assert asked == [("Update Entire Stack?",
                      lut_applier.RGB_STACK_QUESTION.format(n=3))]
    assert applier.canceled is False, "`:116` is the other arm"

    after = _slices(imp)
    assert np.array_equal(after[1], before[1]), (
        "slice 2 is `current`, and `:120` skips it")
    for z in (0, 2):
        assert not np.array_equal(after[z], before[z]), f"slice {z + 1} moved"
    assert imp.current_slice == 2, "`:127` puts it back"
    # `(double)i/n` for i in 1, 3 — two passes, not three, and no `+1`.
    assert IJ.progress == [1 / 3, 3 / 3]


def test_apply_rgb_stack_cancelled_writes_the_field_and_touches_no_slice():
    """`:116-117` — the arm that makes `canceled` (`:15`) something other than dead state.

    Its own case because the field has **no reader** in the class: ij1 leaves it for a caller
    that does not exist, so `:116` is only visible in the field itself, and the only evidence
    `:117` returned is that no slice moved and the progress bar was never told anything.
    """
    imp = _rgb_stack()
    before = _slices(imp)

    applier = lut_applier.LutApplier()
    applier.min, applier.max = 10, 200
    real = IJ.show_message_with_cancel
    IJ.show_message_with_cancel = lambda title, message: False
    IJ.progress.clear()
    try:
        applier.apply_rgb_stack(imp)
    finally:
        IJ.show_message_with_cancel = real

    assert applier.canceled is True, "`:116`"
    assert IJ.progress == [], "`:117` returns before the loop"
    for z, plane in enumerate(_slices(imp)):
        assert np.array_equal(plane, before[z]), f"slice {z + 1} untouched"


def test_the_display_range_gate_is_click_only_and_errors_and_returns(tmp_path):
    """`:36-42` — `IJ.error("Apply LUT", …)` under `!IJ.isMacro()`, **driven rather than
    refused**.

    A click on an 8-bit image whose display range is still 0..255. The guard's `!IJ.isMacro()`
    is why the reference never saw it: every one of the 424 rows ran through `IJ.run`.

    ~~*"It refuses to the modal message-box mechanism"*~~ until
    [#509](https://github.com/aseeber/PyFiji/issues/509), and that sentence was wrong in both
    halves. `IJ.error` is not a message box, and it has been built since #92 — so this arm had
    been refusing for a call the port already had, which is the one defect
    `tools/claim_audit.py` exists to catch and the one shape it cannot see: it checks that a
    refusal does not name a *built* thing, not that it names the thing the arm actually calls.

    Graded on all four of `IJ.error`'s observables plus the `return`, because that is the
    distinction this whole landing turns on — `IJ.show_message` writes **none** of them — and
    because a port that routed the notice through `error` would pass every row-level assertion
    in the suite and fail here. `tests/test_stacks_tools_rows.py` asserts the same pair from
    the notice's side.
    """
    cs.precondition("a", tmp_path / "a")
    macro.set_options(None)
    imp = WindowManager.current_image
    imp.reset_threshold()
    imp.luts[0].min, imp.luts[0].max = 0.0, 255.0
    before = _slices(imp)
    before_logs = len(IJ.logs)

    lut_applier.LutApplier().apply(imp, imp.processor())

    assert IJ.get_error_message() == lut_applier.DISPLAY_RANGE_MESSAGE, "`:37-40`"
    assert IJ.logs[before_logs:] == [
        f"<<error>> {lut_applier.ERROR_TITLE}: {lut_applier.DISPLAY_RANGE_MESSAGE}"]
    assert macro.aborted(), "`IJ.error` with a title aborts (`ij.py:1453-1454`)"
    for z, plane in enumerate(_slices(imp)):
        assert np.array_equal(plane, before[z]), (
            f"`:41` returns above the table, so slice {z + 1} is untouched")


# ---------------------------------------------------------------------------
# 6. The mechanism layer
# ---------------------------------------------------------------------------

def test_stack_processor_apply_table_writes_through_to_the_image(tmp_path):
    """`StackProcessor.applyTable` over every slice, into the image's own planes.

    ij1 swaps the pixel array under one processor per slice, so the write lands in the stack.
    `image_stack.stack_of` hands back views into the `PlaneSource` for the same reason, and
    this is the test that says the write really reaches the `ImagePlus` rather than a copy —
    which is what `StackProcessor.__init__`'s lazy volume exists to keep true.
    """
    imp = ImagePlus("s", np.arange(3 * 4 * 4, dtype=np.uint8).reshape(3, 4, 4))
    table = np.where(np.arange(256) >= 20, 255, 0).astype(np.int32)
    stack_processor.StackProcessor(image_stack.stack_of(imp),
                                  imp.processor()).apply_table(table)
    expected = np.where(np.arange(3 * 4 * 4).reshape(3, 4, 4) >= 20, 255, 0)
    assert np.array_equal(imp.planes.array.reshape(3, 4, 4), expected)


def test_stack_processor_apply_table_refuses_a_stack_that_is_not_eight_bit():
    """The other three processors' `applyTable` are different methods — 65536 entries, or one
    table over three channels. `Thresholder` reaches this only on its GRAY8 arm."""
    imp = ImagePlus("s", np.zeros((2, 4, 4), np.uint16))
    processor = stack_processor.StackProcessor(image_stack.stack_of(imp), imp.processor())
    with pytest.raises(NotTranscribed, match="ShortProcessor"):
        processor.apply_table(np.zeros(256, np.int32))


def test_is_color_lut_is_not_the_negation_of_is_grayscale():
    """`isColorLut` runs over `mapSize`; `isGrayscale` returns false below 256 first.

    So a two-entry grey palette — `centipede-mivart.png`'s, #57's specimen — is **neither**, and
    a transcription that spelled one as the negation of the other would call it colour. The two
    are complements on 256 entries and on nothing else, which is the case this pins.
    """
    grey = lut.grayscale()
    assert grey.is_grayscale() and not grey.is_color()
    colour = lut.Lut(np.stack([np.arange(256, dtype=np.uint8),
                               np.zeros(256, np.uint8),
                               np.zeros(256, np.uint8)], axis=1))
    assert colour.is_color() and not colour.is_grayscale()
    two_grey = lut.Lut(np.array([[0, 0, 0], [255, 255, 255]], np.uint8))
    assert not two_grey.is_color() and not two_grey.is_grayscale(), "neither, and that is ij1's"
    # And the `ImagePlus` gate, which is the half a `Lut` cannot answer.
    imp = ImagePlus("t", np.zeros((2, 2), np.uint8))
    assert not imp.is_color_lut()
    imp.color_model = colour
    assert imp.is_color_lut()


def test_auto_thresholder_names_the_seventeen_methods_and_builds_two_of_them():
    """`AutoThresholder.getMethods()`'s list is surface a click reads; two algorithms are built.

    The list is a drop-down `Thresholder.java:74` draws, so the strings and their **order** are
    observable — `methods[0]` is what an unanswered dialog selects.

    > **The seventeen all refused until [#555](https://github.com/aseeber/PyFiji/issues/555)**,
    > which built `Default` and `IJ_IsoData` because `command-effects.tsv:158` grades the first
    > of them end to end. The split is now *has this tree a number to check it against*, and
    > `BUILT_METHODS` is where that decision is written rather than in this assertion.
    """
    methods = auto_thresholder.get_methods()
    assert len(methods) == 17
    assert methods[0] == "Default"
    assert methods[4] == "IJ_IsoData", "declaration order, not alphabetical"
    assert methods[-1] == "Yen"
    assert thresholder.METHODS is methods
    # Each name is really the enum's, read off the Java.
    enum = (JAVA_DIR / "process" / "AutoThresholder.java").read_text(encoding="utf-8")
    body = enum.split("public enum Method {")[1].split("}")[0]
    assert [line.strip().rstrip(",") for line in body.strip().splitlines()] == list(methods)
    # Fourteen of the seventeen refuse, and `bilevel` answers for *every* name on a
    # one- or two-bin histogram, so the refusal has to be asked on one that is not bilevel.
    flat = [0] * 256
    for i in range(0, 256, 8):
        flat[i] = 10
    refused = [name for name in methods
               if not _answers(auto_thresholder.get_threshold, name, flat)]
    assert refused == [name for name in methods
                       if name not in auto_thresholder.BUILT_METHODS]
    # Batch 12 (`B12-3`): all 17 `AutoThresholder` methods are now transcribed.
    assert len(refused) == 0
    # And a name the enum has no constant for is a `ValueError`, not a refusal — `:92-96`'s
    # `Method.valueOf`, which is a different failure from an untranscribed algorithm.
    with pytest.raises(ValueError):
        auto_thresholder.get_threshold("Nonesuch", flat)


def _answers(call, *args):
    """True when `call` returns rather than refusing — the two-outcome helper above needs."""
    try:
        call(*args)
    except NotTranscribed:
        return False
    return True


def test_the_mask_table_is_255_inside_the_threshold_and_0_outside():
    """`applyThreshold:232-239`, with `fill1` and `fill2` both true.

    **The comparison is `int i` against a `double`**, so a fractional bound widens rather than
    truncating: `51.5` excludes 51 and includes 52. Both specimens' bounds are whole numbers, so
    the reference cannot see it — this is where that rule is held.
    """
    table = thresholder._mask_table(51, 199, 255, 0)
    assert table[50] == 0 and table[51] == 255
    assert table[199] == 255 and table[200] == 0
    fractional = thresholder._mask_table(51.5, 199.5, 255, 0)
    assert fractional[51] == 0 and fractional[52] == 255
    assert fractional[199] == 255
    # And the inverted colour pair, which `:253` also accepts.
    assert thresholder._mask_table(51, 199, 0, 255)[100] == 0


def test_black_background_has_one_accessor_and_prefs_reset_clears_the_override():
    """One static, one reader — and `reset()` clears it, because a refusal can leave it set.

    `MaximumFinder:229` used to read `bit(BLACK_BACKGROUND_BIT)` directly. Two spellings of one
    field is how they drift, and here they would drift *inside a single click*, because
    `Thresholder` holds the field clear for the length of a conversion.
    """
    source = pathlib.Path(
        sys.modules["pyfiji.ij1.maximum_finder"].__file__).read_text(encoding="utf-8")
    assert "prefs.black_background()" in source
    assert "bit(prefs.BLACK_BACKGROUND_BIT)" not in source
    prefs.set_black_background(False)
    assert prefs.black_background() is False
    prefs.reset()
    assert prefs.black_background() == prefs.bit(prefs.BLACK_BACKGROUND_BIT)


# ---------------------------------------------------------------------------
# 7. The two arms of the specimen fork, read off the image rather than the cell
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ran", [("Make Binary", "a")], indirect=True)
def test_the_eight_bit_arm_edits_the_stack_in_place(ran):
    """Specimen A: `:241`'s `StackProcessor.applyTable` over all 17 slices, no new stack.

    The half the cell cannot say: the store is the **same object**, which is what makes the
    runner's reset land for `Apply LUT` on this specimen. Read off the image, because an
    identity is not in any digest.
    """
    imp = WindowManager.current_image
    assert imp.bit_depth() == 8 and imp.stack_size() == 17
    assert set(np.unique(imp.planes.array)) <= {0, 255}, "every slice is a mask"
    assert imp.roi is None and imp.min_threshold == 255.0


@pytest.mark.parametrize("ran", [("Make Binary", "b")], indirect=True)
def test_the_sixteen_bit_arm_replaces_the_stack_with_byteprocessors(ran):
    """Specimen B: `:303-317` builds a fresh 8-bit stack and `setStack` installs it.

    Three consequences the cell records and one it cannot. The recorded three: the bit depth
    falls to 8, the display range comes back to 0..255 from 60000..65535 (the new
    `ByteProcessor`s' field initialisers), and the LUT is the descending ramp
    `createGrayscaleColorModel(!blackBackground)` builds. The fourth is the one this ticket
    turns on — the store is a *different object* — and it is asserted through the row that can
    see it rather than here.
    """
    imp = WindowManager.current_image
    assert imp.bit_depth() == 8 and imp.stack_size() == 16
    assert imp.display_range() == (0.0, 255.0)
    assert set(np.unique(imp.planes.array)) <= {0, 255}
    assert np.array_equal(imp.luts[0].palette, lut.inverting().palette)
    assert imp.min_threshold == 255.0 and imp.max_threshold == 255.0


def test_the_sixteen_bit_arm_refuses_an_image_with_no_threshold(tmp_path):
    """`:292-299` — `ip.convertToByte(true)` then `autoThreshold`, which wants
    `AutoThresholder`.

    Unreachable from any reference row, because ADR 0014's precondition sets a threshold on both
    specimens. Refused rather than skipped, and it unlocks the image on the way out — a refusal
    that left it locked would make the *next* command in a session fail for the wrong reason.
    """
    cs.precondition("b", tmp_path / "b")
    imp = WindowManager.current_image
    imp.reset_threshold()
    with pytest.raises(NotTranscribed, match="auto arm"):
        thresholder.Thresholder().apply_short_or_float_threshold(imp)
    assert not imp.locked
    assert imp.bit_depth() == 16, "nothing was converted"


def test_the_create_new_stack_branch_refuses_and_names_the_red_lut(tmp_path):
    """`:128-134` — `imp.duplicate()`, a `MASK_` title and a `RED_LUT` threshold.

    The checkbox the reference answered `false`. It needs `set_threshold`'s painting arm, so the
    refusal points at the same mechanism `set_threshold`'s does — one mechanism, two doors.
    """
    staged("a", tmp_path / "a")
    macro.set_options("path=x/o.tif create")
    with pytest.raises(NotTranscribed, match="Create new stack"):
        thresholder.Thresholder().convert_stack(WindowManager.current_image)


def test_the_calculate_per_image_checkbox_refuses_and_is_the_click_default(tmp_path):
    """`:135-136` into `convertStackToBinary` — and the static behind it is declared **true**.

    So the arm a *click* takes by default is the refused one, while `:69` forces it false for
    every macro. That is #144's ruling at its sharpest: the invariant cell is one arm of two,
    and here the arm a user reaches is not the arm that was measured.
    """
    assert thresholder._static_use_local is True, "Thresholder.java:32"
    assert "private static boolean staticUseLocal = true;" in THRESHOLDER_JAVA
    staged("a", tmp_path / "a")
    macro.set_options("path=x/o.tif calculate")
    with pytest.raises(NotTranscribed, match="convertStackToBinary"):
        thresholder.Thresholder().convert_stack(WindowManager.current_image)


def test_one_slice_on_a_non_eight_bit_stack_is_ij1s_own_error_and_returns(tmp_path):
    """`:118-121` — *"8-bit stack required to process a single slice."*, then `return`.

    ij1's own error path rather than a PyFiji shortfall, so it returns quietly and changes
    nothing. Reached by the `only` checkbox on the 16-bit specimen, which no cell recorded.
    """
    staged("b", tmp_path / "b")
    macro.set_options("path=x/o.tif only")
    imp = WindowManager.current_image
    thresholder.Thresholder().convert_stack(imp)
    assert imp.bit_depth() == 16, "ij1 declines the whole conversion"
    assert imp.min_threshold == 61259.0, "and leaves the threshold alone"


def test_a_cancelled_dialog_changes_nothing(tmp_path):
    """`:87-88` — `wasCanceled()` returns before `:89`, so no static moves and no pixel does.

    Its own case because the early return is *upstream of the `blackBackground` bracket*: a
    cancel happens before `:100` assigns the field, so there is nothing to restore and the
    restore at `:139` is never reached. That asymmetry is why `prefs.reset()` clears the
    override — see this file's `_clean`.
    """
    staged("a", tmp_path / "a")
    imp = WindowManager.current_image
    before = cs.observable(sorted(cs.PRODUCED))
    instance = thresholder.Thresholder()

    from pyfiji.ij1 import generic_dialog as gd_module

    real = gd_module.GenericDialog.show_dialog

    def cancel(self):
        real(self)
        self.was_canceled = True

    gd_module.GenericDialog.show_dialog = cancel
    try:
        instance.convert_stack(imp)
    finally:
        gd_module.GenericDialog.show_dialog = real
    assert cs.observable(sorted(cs.PRODUCED)) == before
    assert imp.min_threshold == 51.0, "the precondition's threshold, untouched"


# ---------------------------------------------------------------------------
# 8. The ratchets: what the three rows moved
# ---------------------------------------------------------------------------

def test_the_partition_moved_by_exactly_three_rows():
    """#154's own acceptance criterion, as an assertion rather than a claim in a comment.

    Three rows off `NotBuilt` and three onto `runs`, with no mechanism gap in between — which is
    the shape #147's move did *not* have, at 24 and 4. `tests/test_menus.py` holds the absolute
    counts; what is held here is the shape, from the modules' own declarations.
    """
    assert len(thresholder.MENU_ROWS) + len(lut_applier.MENU_ROWS) == 3
    assert set(thresholder.BUILT_LABELS) == set(thresholder.MENU_ROWS)
    assert not getattr(thresholder, "MENU_GAPS", None)
    assert not getattr(lut_applier, "MENU_GAPS", None)
    for label, _, _ in TRIO:
        assert label in executer.COMMANDS
        assert label not in executer.MECHANISM_GAPS


def test_no_module_here_edits_the_registry_funnel():
    """#143's ratchet, restated for the two modules this ticket adds.

    `_register_builtins` names no string, so adding a row is adding a file. Asserted here as
    well as in `tests/test_command_registry.py` because a ticket that reached for the funnel
    would be doing it in *these* modules and this is where a reader of them looks.
    """
    source = pathlib.Path(executer.__file__).read_text(encoding="utf-8")
    body = source.split("def _register_builtins()")[1].split("\ndef ")[0]
    for label in ("Make Binary", "Convert to Mask", "Apply LUT"):
        assert label not in body
    assert "thresholder" not in body and "lut_applier" not in body
