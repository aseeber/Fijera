"""Three rows, six cells, and a gap that was never real — #145.

`Process ▸ Filters ▸ Gaussian Blur...`, `Process ▸ Math ▸ Multiply...` and `Divide...` had
their arithmetic asserted against thousands of committed reference cells by #87 and #95 and
then sat in `executer.MECHANISM_GAPS` for two tickets apiece, where the sentence a user read
named `PlugInFilterRunner` and then, after #106 built it, *"a non-blocking GenericDialog"*.

**Neither mechanism was ever owed by these rows.** `GUI.newNonBlockingDialog(title, imp)` is
a **two-line factory** and both readings stopped at the first line:

    if (Prefs.nonBlockingFilterDialogs && imp!=null && imp.getWindow()!=null) {   // :287
        NonBlockingGenericDialog gd = new NonBlockingGenericDialog(title);
        gd.imp = imp;
        return gd;
    } else
        return new GenericDialog(title);                                          // :292

The else-arm returns the dialog PyFiji has built since #86, and bit 12 of `options2` is
clear in ij1's own `defaultOptions` (`Prefs.java:584` sets bit 1 alone), clear in the team's
`prefs.options2=2`, and recorded clear off the running Fiji in
`docs/wayfinder/prefs-reference.txt:46`. So the guard is asserted here in **three terms** —
the preference, the arm, and the *class* of the object the arm returns — because asserting
the preference alone is the reading that produced the wrong gap, and asserting the arm alone
would not say that it hands back a `GenericDialog` and not a subclass of one.

WHAT REPLACES THE MECHANISM, AND IT IS SMALLER THAN THE ONE IT REPLACED
======================================================================
`IJ.setupDialog(imp, flags)` — the *Process all N images?* box — which all three rows end
`showDialog` with. It is behind `IJ.java:1256`'s `stackSize>1`, so a **single-plane** click
never reaches it, and that is `ij1/image_calculator.py`'s precedent exactly: a working row
with one arm named. The reference's own cells were recorded on a third arm again — the
`macroOptions!=null` return at `:1266`, which is [#144](https://github.com/aseeber/PyFiji/issues/144)'s
subject — and that arm is transcribed, so the committed digests are reproducible.

WHY THE CELLS ARE ASSERTED WITH MACRO OPTIONS SET
=================================================
`tools/command_effects.js:245` drove every row as `IJ.run(label, "path=…")`, which its own
comment calls *"the whole dialog suppression"*. Under macro options `GenericDialog.showDialog`
disposes without showing (`:1509-1512`) and `dispose` then calls the first `DialogListener`
once (`finalizeRecording`, `:1571-1587`) — which is **how these two filters read their
values at all**, since neither `showDialog` calls its own listener the way
`MaximumFinder`'s does. So the options string is not a test convenience: it is the arm the
reference recorded, and reproducing the cell means taking it.

`sigma` and `mulValue` therefore come from the statics, because the options string carries no
`sigma=` or `value=`: 2.0 and 1.25, which is what `gaussian_blur.SIGMA_S` and
`image_math.DEFAULT_MUL_VALUE` hold and what those cells measure.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import executer, gaussian_blur, gui, image_math    # noqa: E402
from pyfiji.ij1 import generic_dialog, ij, image_plus, macro, plugin_filter, prefs  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

#: The three rows this ticket lifted, as `(label, argument)`.
LIFTED = (("Gaussian Blur...", ""), ("Multiply...", "mul"), ("Divide...", "div"))

ROWS = {r["label"]: r for r in cs.effects()}


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, made automatic for this file — see it for what it puts
    back. Macro options are cleared here as well, because `precondition` does not touch them
    and a leaked options string changes what every later dialog in the suite reads."""
    yield
    macro.set_options(None)


@pytest.fixture
def clicked(request, tmp_path):
    """The precondition for one specimen, then the row, through `Executer`. Returns the letter.

    `(label, which)` through `request.param`, because the precondition is stateful and ADR
    0014 re-establishes it per row.
    """
    label, which = request.param
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    macro.set_options(f"path={directory.as_posix()}/o.tif")
    executer.run(label)
    macro.set_options(None)
    return label, which


# ---------------------------------------------------------------------------
# 1. The guard — the pref, the arm, the class
# ---------------------------------------------------------------------------

def test_the_preference_is_clear_by_ij1s_default_and_by_the_teams_file():
    """Term 1, from three independent places rather than from one.

    The default and the loaded value agree here, which is unusual on this map — `Prefs`'
    own `BLACK_BACKGROUND` and `AUTO_RUN_EXAMPLES` both have them disagreeing. So the arm is
    the same on a fresh install and on the team's, and no row's behaviour turns on which
    `IJ_Prefs.txt` is in front of it.
    """
    bit = prefs.NON_BLOCKING_DIALOGS_BIT
    assert (bit.position, bit.mask, bit.loaded, bit.default) == (12, 1 << 12, True, False)
    assert bit in prefs.OPTIONS2_BITS, "or `bit()` would mask it against `options`"
    assert prefs.bit(bit) is False
    # ij1's own default for `options2` on a non-Mac platform (`Prefs.java:584`) — bit 1.
    assert prefs.OPTIONS2_DEFAULT == 1 << 1
    assert prefs.OPTIONS2_DEFAULT & bit.mask == 0
    # And the value read off the running Fiji, which is a third source and the only measured
    # one. The line is `Prefs.nonBlockingFilterDialogs: false`.
    reference = (pathlib.Path(__file__).resolve().parent.parent
                 / "docs" / "wayfinder" / "prefs-reference.txt").read_text(encoding="utf-8")
    assert "Prefs.nonBlockingFilterDialogs: false" in reference


def test_the_guard_has_three_conjuncts_and_each_one_decides_the_arm():
    """Terms 2 and 3, and the third conjunct is the one a preference-only reading misses.

    `imp.getWindow()!=null` — ij1's javadoc says *"and 'imp' is displayed"* — so an
    `ImagePlus` nobody showed takes the else-arm however the bit is set. All four
    combinations are exercised, because a guard asserted on one input is a guard asserted on
    one input.
    """
    import numpy as np

    imp = image_plus.ImagePlus.from_array("x", np.zeros((4, 4), np.uint8))
    assert imp.win is None, "nothing showed it"

    # Bit clear: the else-arm whatever the image is.
    for subject in (None, imp):
        got = gui.new_non_blocking_dialog("T", subject)
        assert type(got) is generic_dialog.GenericDialog, "term 3: the class, not a subclass"
        assert got.title == "T"

    prefs.set(prefs.OPTIONS2, prefs.get(prefs.OPTIONS2)
              | prefs.NON_BLOCKING_DIALOGS_BIT.mask)
    try:
        assert prefs.bit(prefs.NON_BLOCKING_DIALOGS_BIT) is True
        # Bit set, no image and no window: still the else-arm, twice over.
        assert type(gui.new_non_blocking_dialog("T", None)) is generic_dialog.GenericDialog
        assert type(gui.new_non_blocking_dialog("T", imp)) is generic_dialog.GenericDialog
        # All three conjuncts true: the arm that still refuses, and **one statement of it now
        # runs**. [#536](https://github.com/aseeber/PyFiji/issues/536) built
        # `ij.gui.NonBlockingGenericDialog`, so `GUI.java:288`'s construction is real here and
        # what is left is `:289`'s `gd.imp = imp` and the window listener `showDialog` would
        # install from it. The refusal narrowed from *the class* to *one field*, which is why
        # its sentence names a `WindowListener` where it used to name a dialog.
        imp.win = object()
        with pytest.raises(NotTranscribed) as exc:
            gui.new_non_blocking_dialog("T", imp)
        assert "NonBlockingGenericDialog" in str(exc.value)
        assert "WindowListener" in str(exc.value), "the one statement that is left"
        assert "Non-blocking filter dialogs" in str(exc.value), "how to get back to the arm"
        # And the class itself is no longer the thing that is missing.
        from pyfiji.ij1 import non_blocking_generic_dialog as nbgd
        made = nbgd.NonBlockingGenericDialog("T")
        assert isinstance(made, generic_dialog.GenericDialog) and made.modal is False
    finally:
        prefs._session.pop(prefs.OPTIONS2.name, None)


def test_no_caller_can_read_the_fields_the_non_blocking_arm_sets():
    """Why the arms are behaviourally equivalent *for these rows*, from the strongest angle.

    `NonBlockingGenericDialog`'s two extra fields are **package-private**
    (`NonBlockingGenericDialog.java:12-13`: `ImagePlus imp;` and
    `WindowListener windowListener;`), and all four classes that call this factory are in
    `ij.plugin.filter` — a different package. So `gd.imp = imp` at `GUI.java:289` is written
    by the factory and readable only from `ij.gui`: no filter can depend on it, which is a
    structural argument rather than an absence of evidence.

    Asserted here as a **fact about the ij1 source**, because that is what it is, and because
    a reader following `gui.new_non_blocking_dialog`'s docstring should be able to check it
    without a JDK.
    """
    root = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
            / "ImageJ-1.54p" / "ij")
    source = (root / "gui" / "NonBlockingGenericDialog.java").read_text(encoding="utf-8")
    assert "\tImagePlus imp;" in source, "no `public`, no `protected`"
    assert "\tWindowListener windowListener;" in source
    for name in ("Convolver", "GaussianBlur", "ImageMath", "RankFilters"):
        text = (root / "plugin" / "filter" / f"{name}.java").read_text(encoding="utf-8")
        assert "GUI.newNonBlockingDialog" in text, name
        assert "package ij.plugin.filter;" in text, name
        assert "NonBlockingGenericDialog" not in text, f"{name} cannot name the subclass"


def test_the_only_arm_difference_that_could_move_a_key_is_on_the_other_side():
    """`Recorder.resetCommandOptions()` — the one difference that touches a reference key.

    `GenericDialog.notifyListeners` calls it **for the subclass only**
    (`GenericDialog.java:1855-1856`), guarded by `this instanceof
    NonBlockingGenericDialog`. `log` is one of the reference's 41 keys, so a Recorder
    difference is the sort of thing that could reach a cell — and it reaches it on the arm
    this factory does not return here.

    The other candidate is `showHelp`'s modal-versus-not `HTMLDialog` (`:1918-1923`), and it
    is conditional on the URL starting with `<html>`. Of the four callers only `RankFilters`
    calls `addHelp` at all, and with an `http` URL, so all 27 rows take the identical
    `MacroRunner` branch.
    """
    gdsrc = ((pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
              / "ImageJ-1.54p" / "ij" / "gui" / "GenericDialog.java")
             .read_text(encoding="utf-8"))
    assert gdsrc.count("instanceof NonBlockingGenericDialog") == 2, "notifyListeners, showHelp"
    assert "Recorder.resetCommandOptions();" in gdsrc
    rank = ((pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
             / "ImageJ-1.54p" / "ij" / "plugin" / "filter" / "RankFilters.java")
            .read_text(encoding="utf-8"))
    assert 'gd.addHelp(IJ.URL2+"/docs/menus/process.html#outliers");' in rank
    for name in ("Convolver", "GaussianBlur", "ImageMath"):
        text = ((pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
                 / "ImageJ-1.54p" / "ij" / "plugin" / "filter" / f"{name}.java")
                .read_text(encoding="utf-8"))
        # `ImageMath` calls addHelp twice, both on refused arms (`gamma` and `macro`).
        assert "<html>" not in text, name


# ---------------------------------------------------------------------------
# 2. The three rows, and both of each row's whole cells
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("label,arg", LIFTED)
def test_each_row_is_registered_and_no_longer_refuses(label, arg):
    """The lift itself, and `is_built` is the survey tool's own test of it.

    So this file and `command_survey --pane pyfiji` cannot disagree about what *runs* means.
    All three go through `PlugInFilterRunner` rather than `plugin.run(arg)`, which
    `executer.is_filter` picks by asking for `setup` — `IJ.runPlugIn`'s else-arm
    (`IJ.java:215-218`).
    """
    factory, argument = executer.COMMANDS[label]
    assert argument == arg
    # **Per label as of #141**, and `ImageMath` is one of the two classes that made the
    # difference matter: it is registered under `Multiply...` and `Divide...`, and its
    # `BUILT_LABELS` is both of them. The other seventeen `Process ▸ Math` rows are registered
    # under `NotBuilt` and are not this class's labels at all.
    assert cs.is_built(factory, label)
    assert executer.is_filter(factory)
    assert label not in executer.MECHANISM_GAPS


@pytest.mark.parametrize("clicked", [(label, which) for label, _ in LIFTED
                                     for which in ("a", "b")], indirect=True)
def test_the_whole_cell_matches_fijis_own(clicked):
    """**The ticket.** Every key the reference recorded, in its own order, as one string.

    `after_a`/`after_b` and not `obs_a`/`obs_b`: the after-side is what ADR 0014 compares,
    because a before-value belongs to the precondition and the precondition differs between
    specimens by construction.

    Two keys for `Gaussian Blur...` and one each for the other two, which is itself the
    controlled comparison `gaussian_blur.GaussianBlur.run`'s docstring rests on — see the
    next test.
    """
    label, which = clicked
    cell = ROWS[label]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys, "a cell with no keys would make this vacuous"
    assert set(keys) <= set(cs.PRODUCED), "or `observable` would raise instead of comparing"
    assert cs.observable(keys) == cell


@pytest.mark.parametrize("label", [label for label, _ in LIFTED])
def test_all_three_are_specimen_dependent_which_is_fijis_property_not_ours(label):
    """Read off the reference, never derived from PyFiji — ADR 0014's own argument.

    *"The observable differs between the specimens"* is a property of **Fiji**, measured once
    in the `tier` column. Asserted about PyFiji it would be a second way of saying the same
    thing and an unbuilt row would satisfy the invariant version for free.
    """
    row = ROWS[label]
    assert row["tier"] == "specimen-dependent"
    assert row["after_a"] != row["after_b"]
    assert row["outcome_a"] == row["outcome_b"] == "OK"


def test_the_threshold_clear_is_set_pixels_and_multiply_is_the_control():
    """`img.thr=none` on one row and absent on two — the same runner, one path difference.

    This is the term that cost the most to get right, and the evidence for it is a controlled
    comparison already sitting in the committed reference rather than a reading:

    * All three rows go through `PlugInFilterRunner` with the precondition's `thr=51-199` /
      `61259-62009`, so `resetBinaryThreshold` (`:123`) is a **no-op** on all three — its
      guard is `minThreshold==maxThreshold`, and min never equals max here.
    * `GaussianBlur.run` reaches `setPixels(int, FloatProcessor)`, whose Byte/Short/Float
      overrides all end `setMinAndMax(...)`, and all three of those clear the threshold
      (`ByteProcessor.java:471` inline, `ShortProcessor.java:276` and
      `FloatProcessor.java:132` via `resetThreshold`).
    * `ImageMath`'s two arms are `ip.multiply(...)` in place and never touch `setMinAndMax`.

    So the flags differ only in `PARALLELIZE_STACKS` and the cells differ in exactly the key
    the one path difference predicts. `plugin_filter_runner.py`'s named absence for `:123`
    stays true; the two are different lines with the same effect and only one of them fires.
    """
    assert "img.thr=none" in ROWS["Gaussian Blur..."]["after_a"]
    assert "img.thr=none" in ROWS["Gaussian Blur..."]["after_b"]
    for label in ("Multiply...", "Divide..."):
        assert "img.thr" not in ROWS[label]["after_a"], label
        assert "img.thr" not in ROWS[label]["after_b"], label
    # The precondition's threshold is a *range*, which is what makes `resetBinaryThreshold`
    # inert — read off the reference's own before-value rather than from the formula.
    assert "thr=51-199" in ROWS["Gaussian Blur..."]["pre_a"]
    assert "thr=61259-62009" in ROWS["Gaussian Blur..."]["pre_b"]
    # And the flags, which is the other half of "same runner": neither row carries
    # KEEP_THRESHOLD or NO_CHANGES, so `:122`'s guard is open for both.
    for flags in (gaussian_blur.SETUP_FLAGS, image_math.FLAGS):
        assert not flags & plugin_filter.KEEP_THRESHOLD
        assert not flags & plugin_filter.NO_CHANGES
    assert (image_math.FLAGS ^ gaussian_blur.SETUP_FLAGS
            == plugin_filter.PARALLELIZE_STACKS), "the only flag they differ in"


# ---------------------------------------------------------------------------
# 3. IJ.setupDialog — the mechanism that replaced the one that was not there
# ---------------------------------------------------------------------------

def test_a_single_plane_never_reaches_the_process_stack_box():
    """`IJ.java:1256`'s `stackSize>1` is the whole guard, and it is why these rows landed.

    A one-slice image returns `flags` unchanged with no dialog, so the three rows work end to
    end on the commonest case. This is `image_calculator`'s precedent — a working row with
    one arm named — and #144's *"use the free control"* item arriving as a transcription.
    """
    import numpy as np

    one = image_plus.ImagePlus.from_array("one", np.zeros((4, 4), np.uint8))
    assert one.stack_size() == 1
    assert ij.setup_dialog(one, 7) == 7
    assert ij.setup_dialog(None, 7) == 7, "the imp==null arm, `:1251-1254`"


def test_a_stack_takes_the_macro_arm_or_opens_the_box():
    """The two arms above the dialog, and the reference took the first of them.

    `macroOptions!=null` is tested **before** the `YesNoCancelDialog` (`:1262`), so an options
    string with no `stack ` in it returns `flags` and the filter processes one plane of a
    stack — which is how all 90 of the reference's `setupDialog` rows were recorded and is
    [#144](https://github.com/aseeber/PyFiji/issues/144)'s finding. With no options at all a
    click reaches the box, and since [#620](https://github.com/aseeber/PyFiji/issues/620)
    the box is built: three answers rather than a refusal, and the message carries this
    stack's own slice count.

    **`:1270`'s note is a capability test and not a question about the image.** A filter
    declaring `NO_CHANGES` writes nothing, so there is nothing to undo and the warning is
    dropped — two calls over the same stack, differing only in the flag word, differ in the
    message.
    """
    import numpy as np
    from pyfiji.ij1 import yes_no_cancel_dialog

    stack = image_plus.ImagePlus.from_array("st", np.zeros((3, 4, 4), np.uint8))
    macro.set_options("path=x.tif")
    assert ij.setup_dialog(stack, 7) == 7, "no `stack `, so one plane — the reference's arm"
    macro.set_options("stack path=x.tif")
    assert ij.setup_dialog(stack, 7) == 7 | plugin_filter.DOES_STACKS
    macro.set_options(None)

    seen = []

    def press(button):
        def listener(d):
            seen.append(d)
            d.action_performed(button)
        yes_no_cancel_dialog.show_listener = listener

    press("cancel")
    assert ij.setup_dialog(stack, 7) == plugin_filter.DONE               # :1273-1274
    assert seen[0].title == ij.PROCESS_STACK_TITLE
    assert "Process all 3 images?" in seen[0].msg, "the box, with this stack's own count"
    assert "no Undo" in seen[0].msg                                      # :1270
    press("yes")
    assert ij.setup_dialog(stack, 7) == 7 | plugin_filter.DOES_STACKS    # :1288
    press("no")
    assert ij.setup_dialog(stack, 7) == 7                                # :1293

    press("cancel")
    ij.setup_dialog(stack, plugin_filter.NO_CHANGES)
    assert seen[-1].msg == "Process all 3 images?", "NO_CHANGES drops the note"


@pytest.mark.parametrize("label,arg", LIFTED)
def test_the_click_asks_process_stack_and_cancel_moves_no_pixel(label, arg, tmp_path):
    """The row's own answer to the arm it does not have — through **two** shown dialogs.

    The precondition's specimens are stacks (17 and 16 slices), so this is the click a user
    takes today with the reference's own image in front of them: the filter's own dialog
    opens, OK is pressed, and *then* the *Process all N images?* box is raised. Cancel is
    `PlugInFilter.DONE`, which `PlugInFilterRunner` reads as *do nothing* — so not a pixel
    moves, which is the assertion that used to be made about a refusal and is now made
    about an answer ([#620](https://github.com/aseeber/PyFiji/issues/620)).

    Macro options are cleared for exactly this reason — with them set, `IJ.setupDialog`
    returns at `:1266` and never reaches the box, which is the arm the reference recorded and
    the arm the cells above assert. So both dialogs have to be really shown, which means the
    doors and the measurer stubs `test_new_image.py` established: `crude` is 7 px a character
    and not one assertion here is a coordinate.
    """
    from pyfiji.ij1 import yes_no_cancel_dialog

    def ok(gd):
        gd.was_oked = True

    seen = []

    def cancel(d):
        seen.append(d)
        d.action_performed("cancel")

    saved = (generic_dialog.show_listener, generic_dialog.measurer)
    directory = tmp_path / "a"
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition("a", directory)
    before = cs.snapshot()["img.px"]
    assert WindowManager.current_image.stack_size() == 17
    assert macro.get_options() is None, "a click, not a macro"
    try:
        generic_dialog.show_listener = ok
        generic_dialog.measurer = lambda: (lambda text, font=None: 7 * len(text))
        yes_no_cancel_dialog.show_listener = cancel
        executer.run(label)
    finally:
        generic_dialog.show_listener, generic_dialog.measurer = saved
    assert len(seen) == 1, "one Process Stack? box per click"
    assert seen[0].title == ij.PROCESS_STACK_TITLE
    assert "Process all 17 images?" in seen[0].msg
    assert cs.snapshot()["img.px"] == before, "DONE, so not a pixel moved"


# ---------------------------------------------------------------------------
# 4. The two showDialogs, term by term
# ---------------------------------------------------------------------------

def test_gaussian_blurs_dialog_offers_scaled_units_only_off_the_plural_form():
    """`!getUnits().equals("pixels")` — the **plural**, which is why the test is not `scaled()`.

    An uncalibrated image's `unit` is the singular `"pixel"` and `getUnits()` pluralises it
    (`Calibration.java:159-175`), so comparing the raw field would offer the checkbox on
    every image and force-clear `sigmaScaled` on none. Both of ADR 0014's specimens are
    uncalibrated, so `hasScale` is false in every recorded cell — which is exactly why this
    branch needs a specimen built to show it.
    """
    import numpy as np
    from pyfiji.ij1.calibration import Calibration

    assert Calibration().get_units() == "pixels"
    assert Calibration(unit="micron").get_units() == "microns"
    assert Calibration(unit="inch").get_units() == "inches"
    assert Calibration(unit="mm").get_units() == "mm", "everything else, unchanged"

    imp = image_plus.ImagePlus.from_array("x", np.zeros((8, 8), np.uint8))
    filt = gaussian_blur.GaussianBlur(sigma_scaled=True)
    filt.setup("", imp)
    macro.set_options("path=x.tif")
    filt.show_dialog(imp, "Gaussian Blur...", None)
    assert filt.has_scale is False
    assert filt.sigma_scaled is False, "`:93` force-clears it when there is no scale"

    imp.calibration = Calibration(pixel_width=0.5, pixel_height=0.25, unit="micron")
    scaled = gaussian_blur.GaussianBlur(sigma_scaled=True)
    scaled.setup("", imp)
    scaled.show_dialog(imp, "Gaussian Blur...", None)
    assert scaled.has_scale is True
    macro.set_options(None)


def test_the_radius_rewrite_is_two_halves_of_one_macro_compatibility_rule():
    """`radius=` → `sigma=` at `:81-86`, then `sigma /= 2.5` at `:103`.

    A pre-1.38u macro said `radius`, meaning 2.5 sigma. The division is guarded by
    `oldMacro`, **not** by the presence of `sigma=` in the options — so a modern macro that
    happens to say `sigma=5` is not divided, and an old one that says `radius=5` becomes
    sigma 2. Two lines forty apart, and getting one without the other is a factor of 2.5 in
    every pixel.
    """
    import numpy as np

    imp = image_plus.ImagePlus.from_array("x", np.zeros((8, 8), np.uint8))
    old = gaussian_blur.GaussianBlur()
    old.setup("", imp)
    macro.set_options("radius=5 path=x.tif")
    old.show_dialog(imp, "Gaussian Blur...", None)
    assert old.sigma == 2.0, "5 rewritten to sigma=5, then divided by 2.5"
    assert "sigma=5" in macro.get_options(), "the options string itself was rewritten"

    modern = gaussian_blur.GaussianBlur()
    modern.setup("", imp)
    macro.set_options("sigma=5 path=x.tif")
    modern.show_dialog(imp, "Gaussian Blur...", None)
    assert modern.sigma == 5.0, "no oldMacro, no division"
    macro.set_options(None)


def test_the_statics_move_only_on_an_interactive_invocation():
    """`if (options==null)` at `:99` and `ImageMath:427`/`:466` — the same rule twice.

    A macro neither reads nor writes the remembered value, which is why #95's reference —
    driven entirely through `IJ.run(label, options)` — measures `DEFAULT_MUL_VALUE`'s 1.25
    and #87's measures sigma 2. Two clicks in a row see each other's value; a macro sees
    neither.
    """
    import numpy as np

    imp = image_plus.ImagePlus.from_array("x", np.zeros((8, 8), np.uint8))
    saved = gaussian_blur.SIGMA_S, image_math.LAST_MUL_VALUE
    try:
        macro.set_options("sigma=7 path=x.tif")
        blur = gaussian_blur.GaussianBlur()
        blur.setup("", imp)
        blur.show_dialog(imp, "Gaussian Blur...", None)
        assert blur.sigma == 7.0
        assert gaussian_blur.SIGMA_S == saved[0], "a macro leaves the static alone"
        macro.set_options(None)
    finally:
        gaussian_blur.SIGMA_S, image_math.LAST_MUL_VALUE = saved
    assert image_math.LAST_MUL_VALUE == image_math.DEFAULT_MUL_VALUE == 1.25


def test_the_two_listeners_take_opposite_sides_of_the_veto():
    """`GaussianBlur` returns false and disables OK; `ImageMath` returns true and sets
    `canceled`.

    Both are `DialogListener`s on filters the same runner serves, and their tails do
    different things with an invalid number — which is the sort of asymmetry a transcription
    smooths over by accident. `GaussianBlur.java:109-110` returns false on a negative sigma
    *or* an invalid number, so OK goes grey. `ImageMath.java:505-509` returns **true** unless
    the dialog was already OK'd, and sets `canceled` instead — so `run` returns the plane
    untouched rather than the dialog refusing to close.
    """
    import numpy as np
    from pyfiji.ij1.ij import IJ

    imp = image_plus.ImagePlus.from_array("x", np.zeros((8, 8), np.uint8))
    blur = gaussian_blur.GaussianBlur()
    blur.setup("", imp)
    macro.set_options("sigma=-1 path=x.tif")
    gd = generic_dialog.GenericDialog("T")
    gd.add_numeric_field("Sigma (Radius):", -1.0, 2)
    assert blur.dialog_item_changed(gd, None) is False, "the veto"

    math = image_math.ImageMath()
    math.setup("mul", imp)
    # **The options come off before this dialog is built, and
    # [#431](https://github.com/aseeber/PyFiji/issues/431) is why.** `gd.wasOKed()` is
    # `return wasOKed || macro` (`GenericDialog.java:1183-1185`) — a macro-driven dialog
    # always reports OK — and `generic_dialog.was_oked` was a plain field here until that
    # ticket made the `|| macro` reachable. So a `gd2` constructed *under* options is one
    # `ImageMath.java:506` treats as OK'd, and the three assertions below are about the
    # other case: a live dialog the user has not pressed anything on yet. The macro case is
    # asserted on its own at the end.
    macro.set_options(None)
    gd2 = generic_dialog.GenericDialog("Multiply")
    gd2.add_numeric_field("Value: ", 2.0, 3, 12, None)
    assert math.dialog_item_changed(gd2, None) is True
    assert math.canceled is False
    # `reset_counters` between calls is `notify_listeners`' own first line (`:1852`): the
    # field indexes are per-notification, so a test that called the listener twice without it
    # would be reading past the end of the dialog rather than reading it again.
    gd2.reset_counters()
    gd2.invalid_number = True
    assert math.dialog_item_changed(gd2, None) is True, "still true — OK stays enabled"
    assert math.canceled is True, "and this is what `run` reads first"
    gd2.reset_counters()
    gd2.invalid_number = True
    gd2.was_oked = True
    IJ.logs.clear()
    assert math.dialog_item_changed(gd2, None) is False, "only once the user has OK'd"
    assert any("Value is invalid" in line for line in IJ.logs), "IJ.error, once"

    # And the macro's side of the same `if`: a dialog built under options reports OK
    # without anything having been pressed, so the very first invalid number errors and
    # vetoes. `GenericDialog.java:1184`'s `|| macro`, which is the whole difference.
    macro.set_options("value=2")
    gd3 = generic_dialog.GenericDialog("Multiply")
    gd3.add_numeric_field("Value: ", 2.0, 3, 12, None)
    assert gd3.was_oked is True, "no button was pressed and it still says OK"
    gd3.invalid_number = True
    IJ.logs.clear()
    assert math.dialog_item_changed(gd3, None) is False
    assert any("Value is invalid" in line for line in IJ.logs)
    macro.set_options(None)


def test_multiply_confines_itself_to_the_rois_rectangle():
    """`process`' loop bounds, and the display range that is *not* the slice's.

    ADR 0014's precondition sets `roi=32,32,16,16`, so the recorded cell is a multiply over
    256 of 4096 pixels. The slicing and the trap are the same as they were when this was
    `ImageMath._multiply`: ij1 read `getMin()`/`getMax()` over the **whole** array before the
    switch, so the range a windowed call carries is the plane's and not the window's.

    **`_multiply` became `_process` at
    [#307](https://github.com/aseeber/PyFiji/issues/307)**, when thirteen more arms came
    through the same door and the method needed an op code. The rule it is asserting did not
    move — but it now covers the arms `image_processor.multiply`'s docstring had explicitly
    *excluded*: `LOG` and `EXP` on a 16-bit plane read the range inside the loop, and slicing
    is exact for them too **because the range is carried**, which
    `test_image_math.test_a_roi_bounds_the_loop_and_never_the_range_the_arm_scales_by` is the
    assertion for.
    """
    import numpy as np
    from pyfiji.ij1 import image_processor

    pixels = np.arange(64, dtype=np.uint16).reshape(8, 8) * 100
    plane = image_processor.Plane(pixels.copy(), image_processor.GRAY16)
    whole = image_math.ImageMath._process(plane, image_processor.MULT, 2.0, None)
    part = image_math.ImageMath._process(plane, image_processor.MULT, 2.0, (2, 2, 3, 3))

    assert not np.array_equal(whole.pixels, part.pixels)
    assert np.array_equal(part.pixels[2:5, 2:5], whole.pixels[2:5, 2:5]), "inside"
    assert np.array_equal(part.pixels[0, :], pixels[0, :]), "outside, untouched"
    # The range is the plane's either way, which is the half a slice-only version gets wrong.
    assert (part.dmin, part.dmax) == (whole.dmin, whole.dmax)
