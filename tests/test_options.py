"""`ij.plugin.Options` — the row that runs, the six that refuse, and the four settings.

[#224](https://github.com/aseeber/PyFiji/issues/224) built `Edit ▸ Options ▸ Conversions...`
out of `ij/plugin/Options.java`. The dialog is driven through the **macro door**, which is
the only headless one: `GenericDialog.getNextBoolean` reads a bare key's *presence* out of
the thread's option string, so `"scale calibrate "` ticks two boxes and omitting a key is
the only way to leave one clear.
"""
from __future__ import annotations

import pytest

from pyfiji.ij1 import color_processor, macro, options, prefs
from pyfiji.ij1.options import NOT_TRANSCRIBED, Options
from pyfiji.ij1.shortfall import NotTranscribed


@pytest.fixture(autouse=True)
def _isolated():
    """Every one of these settings is a static that outlives its row, which is the whole
    subject — so each test starts from ij1's startup values and puts them back."""
    before = (prefs.get(prefs.DO_SCALING), prefs.get(prefs.CALIBRATE_CONVERSIONS),
              prefs.get(prefs.WEIGHTED_COLOR),
              prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS),
              color_processor.weighting_factors())
    prefs.set(prefs.DO_SCALING, True)
    prefs.set(prefs.CALIBRATE_CONVERSIONS, False)
    prefs.set(prefs.WEIGHTED_COLOR, False)
    prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, False)
    color_processor.set_weighting_factors(*color_processor.DEFAULT_WEIGHTS)
    macro.batch_mode = True
    try:
        yield
    finally:
        macro.set_options(None)
        macro.batch_mode = False
        (do_scaling, calibrate, weighted, full, weights) = before
        prefs.set(prefs.DO_SCALING, do_scaling)
        prefs.set(prefs.CALIBRATE_CONVERSIONS, calibrate)
        prefs.set(prefs.WEIGHTED_COLOR, weighted)
        prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, full)
        color_processor.set_weighting_factors(*weights)


#: What "every box clear" spells. **Not the empty string**, which `Macro.setOptions`
#: *removes* the entry for (`Macro.java:99-100`) — so an empty options string is not a macro
#: with no arguments, it is no macro at all, and the dialog then tries to lay itself out
#: against a font measurer no headless test has. A single space is a macro whose every
#: checkbox key is absent, which is the state being asked for.
NO_BOXES = " "


def run_dialog(option_string: str) -> None:
    """`Conversions...` through the macro door. The trailing space matters — a bare key at
    the end of the string only matches because `Macro.getOptions` appends one."""
    macro.set_options(option_string or NO_BOXES)
    try:
        Options().run("conv")
    finally:
        macro.set_options(None)


# -- the registration ------------------------------------------------------------------
def test_every_label_the_class_answers_is_registered_and_the_argument_is_the_props_value():
    """Seven rows, and the arguments are `IJ_Props.txt`'s and not invented.

    **Including the trailing space in `Reset... `**, which is the kind of detail that makes
    a row silently unreachable rather than visibly broken: `Executer` looks the label up by
    string, so a stripped one matches nothing and the menu draws a row that does nothing.
    """
    assert set(options.MENU_ROWS) == set(options.LABELS)
    assert options.MENU_ROWS["Conversions..."] == "conv"
    assert "Reset... " in options.MENU_ROWS, "the trailing space is IJ_Props.txt's"
    assert options.MENU_COMMAND is Options


def test_the_six_unbuilt_arguments_refuse_by_naming_a_mechanism():
    """A refusal that names nothing is a refusal no ticket can pick up.

    Walked off `NOT_TRANSCRIBED` rather than listed here, so an argument added to the
    dispatch without an entry raises `KeyError` from `refuse` and this test says so.
    """
    for label, arg in options.MENU_ROWS.items():
        if label in options.BUILT_LABELS:
            continue
        with pytest.raises(NotTranscribed) as exc:
            Options().run(arg)
        assert NOT_TRANSCRIBED[arg] in str(exc.value)
        assert "Options.java:" in str(exc.value), "cite the site, not just the shortfall"


def test_an_unknown_argument_does_nothing_because_ij1s_chain_has_no_else():
    """`:30` — `Executer` arriving with an argument outside the table would mean the command
    table was wrong, and a silent no-op is what ij1 would do with it."""
    Options().run("no-such-argument")
    assert prefs.get(prefs.DO_SCALING) is True


def test_every_not_transcribed_entry_is_reachable_or_is_the_one_that_is_not_a_row():
    """`NOT_TRANSCRIBED` holds seven entries for seven rows, and the seventh is deliberate.

    `weights` names the shortfall the *built* row leaves behind — the reader PyFiji has not
    got for one of the four settings it now stores. Asserting the split keeps a dead entry
    from accumulating: everything here is either an argument or that one, and nothing else.

    **`full` was the other until [#427](https://github.com/aseeber/PyFiji/issues/427)**,
    which built `ShortProcessor.invert` for `Edit ▸ Invert` and so gave
    `Prefs.fullRange16bitInversions` the reader its entry said it lacked. This assertion is
    what made removing the entry compulsory rather than optional: a sentence that stopped
    being true would otherwise have stayed in the table with nothing to notice it.
    """
    arguments = set(options.LABELS.values())
    # Batch 33 (`B33-4`): `weights` landed (`type_converter.convert_rgb_to_byte`); `NOT_TRANSCRIBED` is empty.
    assert set(NOT_TRANSCRIBED) - arguments == set()
    # Batch 6 (B6-7) built all remaining 6 Options arms (`dicom`, `fresh-start`, `io`, `line`, `misc`, `reset`).
    assert arguments - set(NOT_TRANSCRIBED) == arguments


# -- the four settings -----------------------------------------------------------------
def test_the_four_checkboxes_write_the_four_settings_in_dialog_order():
    """`:186-189`, and **order is the failure mode**: `GenericDialog` hands checkboxes back
    positionally, so swapping two of these four statements stores each value under the
    other's name and nothing raises. Driven one box at a time so a swap cannot survive.
    """
    for key, pref in (("scale", prefs.DO_SCALING),
                      ("calibrate", prefs.CALIBRATE_CONVERSIONS),
                      ("weighted", prefs.WEIGHTED_COLOR),
                      ("full", prefs.FULL_RANGE_16BIT_INVERSIONS)):
        prefs.set(prefs.DO_SCALING, False)
        prefs.set(prefs.CALIBRATE_CONVERSIONS, False)
        prefs.set(prefs.WEIGHTED_COLOR, False)
        prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, False)
        color_processor.set_weighting_factors(*color_processor.DEFAULT_WEIGHTS)
        run_dialog(key + " ")
        assert prefs.get(pref) is True, key
        others = [p for p in (prefs.DO_SCALING, prefs.CALIBRATE_CONVERSIONS,
                              prefs.WEIGHTED_COLOR, prefs.FULL_RANGE_16BIT_INVERSIONS)
                  if p is not pref]
        # `calibrate` is the one box that legitimately sets a second setting — `:190-191`
        # — so it is exempted here and asserted on its own below.
        if key != "calibrate":
            assert not any(prefs.get(p) for p in others), f"{key} moved something else"


def test_ticking_calibrate_forces_scale_when_converting_on():
    """`:190-191`. A calibrated conversion scales unconditionally
    (`ImageConverter.java:99` passes a literal `true`), so ij1 makes the stored setting
    agree with what will happen rather than leaving it saying something false.

    Asserted from `scale` **clear**, which is the only starting point that can tell the
    postlude from the checkbox: with `scale` ticked too, both spellings pass.
    """
    prefs.set(prefs.DO_SCALING, False)
    run_dialog("calibrate ")
    assert prefs.get(prefs.CALIBRATE_CONVERSIONS) is True
    assert prefs.get(prefs.DO_SCALING) is True


def test_cancelling_writes_nothing():
    """`:184-185`. The four settings are statics that outlive the row, so a dialog that
    wrote on cancel would leave the application changed by a click the user took back.

    **The macro door cannot reach this branch**, which is why the dialog is substituted
    rather than driven: under macro options `showDialog` returns without a peer and
    `wasCanceled` is false by construction. So the option string here says *tick all four*
    and the assertion is that none of them landed — a transcription that dropped the early
    return would pass every other test in this module and fail only this one.
    """
    prefs.set(prefs.DO_SCALING, False)
    real = options.GenericDialog

    class Cancelled(real):
        @property
        def was_canceled(self):
            return True

    options.GenericDialog = Cancelled
    try:
        run_dialog("scale calibrate weighted full ")
    finally:
        options.GenericDialog = real
        macro.reset_abort()
    assert prefs.get(prefs.DO_SCALING) is False
    assert prefs.get(prefs.CALIBRATE_CONVERSIONS) is False
    assert prefs.get(prefs.WEIGHTED_COLOR) is False
    assert color_processor.weighting_factors() == color_processor.DEFAULT_WEIGHTS


# -- the weights, which leave this submenu -------------------------------------------
def test_unticking_weighted_restores_thirds_and_ticking_it_writes_bt601():
    """`:192-195`, and this dialog rewrites `ColorProcessor`'s statics on the way out — so
    accepting it changes the arithmetic of every RGB conversion in the application."""
    run_dialog("weighted ")
    assert color_processor.weighting_factors() == color_processor.WEIGHTED_WEIGHTS
    run_dialog("")
    assert color_processor.weighting_factors() == color_processor.DEFAULT_WEIGHTS


def test_accepting_with_weighted_already_ticked_keeps_custom_weights():
    """**The asymmetry**, `:194-195`: the weighted triple is written only when the box has
    just *become* ticked, because `weighted` is the state on the way in.

    So a user who set custom weights from a macro and re-accepts this dialog keeps them,
    where unticking the box discards them. Transcribed as ij1 wrote it, and pinned here
    because the natural "fix" — writing BT.601 whenever the box is ticked — is a one-word
    edit that silently destroys a setting.
    """
    color_processor.set_weighting_factors(0.5, 0.25, 0.25)
    assert color_processor.weighted() is True
    run_dialog("weighted ")
    assert color_processor.weighting_factors() == (0.5, 0.25, 0.25)


def test_the_checkbox_label_carries_the_weights_when_they_are_not_thirds():
    """`:177-180`. The prompt is computed from live state, so the dialog's own width
    depends on a static — which matters to anything measuring geometry.

    `IJ.d2s` at its default of two decimals **pads** rather than trims, so 0.299 draws as
    `0.30` — measured under `jjs`, because "two decimals" admits both spellings and the
    label is a string a user reads. The label is lossy and the stored weights are not.
    """
    labels = []
    real = options.GenericDialog

    class Recording(real):
        def add_checkbox(self, label, default_value):
            labels.append(label)
            return super().add_checkbox(label, default_value)

    options.GenericDialog = Recording
    try:
        run_dialog("")
        assert "Weighted RGB conversions" in labels
        labels.clear()
        color_processor.set_weighting_factors(*color_processor.WEIGHTED_WEIGHTS)
        run_dialog("weighted ")
        assert "Weighted RGB conversions (0.30,0.59,0.11)" in labels
    finally:
        options.GenericDialog = real


def test_weighted_is_derived_from_the_live_factors_and_compared_exactly():
    """`:171` uses `==` against `1d/3d` and the tolerant version beside it is commented out.

    So the checkbox reads *ticked* for weights that differ from thirds in the last bit,
    and `color_processor.weighted` reproduces that rather than improving on it.
    """
    assert color_processor.weighted() is False
    color_processor.set_weighting_factors(1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0 + 1e-17)
    assert color_processor.weighted() is False, "1e-17 is below the ULP; still thirds"
    color_processor.set_weighting_factors(0.3333333333333333, 1.0 / 3.0, 1.0 / 3.0)
    assert color_processor.weighted() is False, "the literal IS the nearest double"
    color_processor.set_weighting_factors(0.3333333, 1.0 / 3.0, 1.0 / 3.0)
    assert color_processor.weighted() is True, "seven decimals is a different double"


# -- the row this one exists for ------------------------------------------------------
def test_the_dialog_is_what_makes_the_calibrated_conversion_reachable():
    """The point of the whole ticket, end to end and through two menus.

    `Image ▸ Type ▸ 8-bit` has a branch guarded on `Prefs.calibrateConversions`, and
    `Options.java:187` is the only thing in ij1's user interface that can set it. Before
    this row existed the branch raised `NotTranscribed`; after it, a click here changes
    what a click there does.
    """
    import numpy as np

    from pyfiji.ij1 import image_converter
    from pyfiji.ij1.image_plus import ImagePlus

    def eight_bit():
        a = np.full((4, 5), 1000, dtype=np.uint16)
        a[:, 3:5] = 40000
        a[1:2, 1:2] = 65535
        imp = ImagePlus("plain16", a)
        imp.set_display_range(500, 3000)
        image_converter.ImageConverter(imp).convert_to_gray8()
        return imp

    plain = eight_bit()
    run_dialog("calibrate ")
    calibrated = eight_bit()

    assert not np.array_equal(plain.plane(), calibrated.plane()), "the flag moved pixels"
    assert plain.calibration.value_unit == "Gray Value"
    assert calibrated.calibration.value_unit == "8-bit converted"
