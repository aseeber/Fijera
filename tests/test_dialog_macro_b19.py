"""Tests for Batch 19 (`B19-1`) `Dialog.*` macro dialog built-ins (`Functions.do_dialog`)."""
from __future__ import annotations

import math

import numpy as np
import pytest

from pyfiji.ij1 import generic_dialog, image_plus, macro
from pyfiji.ij1.functions import Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


def _fixed_measure(text: str, font=None) -> int:
    """Deterministic text-width measurer for `GenericDialog.layout` without Qt."""
    per_char = 6 if (font is not None and font[1] <= 10) else 7
    return len(text) * per_char


@pytest.fixture(autouse=True)
def _clean_dialog_macro_state():
    """Isolate `Macro` options, `WindowManager`, and `generic_dialog.show_listener`."""
    saved_listener = generic_dialog.show_listener
    saved_measurer = generic_dialog.measurer
    macro.reset()
    WindowManager.reset()
    yield
    generic_dialog.show_listener = saved_listener
    generic_dialog.measurer = saved_measurer
    macro.reset()
    WindowManager.reset()


def _install_stub_dialog_listener(on_show=None):
    """Install a headless `generic_dialog.show_listener` + measurer (never calls `.show()`)."""
    seen: list[generic_dialog.GenericDialog] = []
    generic_dialog.measurer = lambda: _fixed_measure

    def _stub(gd: generic_dialog.GenericDialog) -> None:
        seen.append(gd)
        if on_show is not None:
            on_show(gd)
        else:
            gd.was_oked = True
            gd.was_canceled = False

    generic_dialog.show_listener = _stub
    return seen


def _run_macro(code: str, options: str = "") -> list[str]:
    """Run macro via `Macro_Runner().run_macro` (with optional `Macro.setOptions`)."""
    start = len(IJ.logs)
    if options:
        macro.set_options(options)
    result = Macro_Runner().run_macro(code, "")
    assert result != "[aborted]", f"macro aborted unexpectedly: {code!r}"
    return list(IJ.logs[start:])


# -- 1. Inventory & remaining absences ---------------------------------------------------


def test_dialog_members_inventory_and_remaining_absences():
    built = set(Functions.DIALOG_MEMBERS)
    absent = set(Functions.DIALOG_MEMBERS_ABSENT)
    assert len(Functions.DIALOG_MEMBERS) == 26
    assert Functions.DIALOG_MEMBERS_ABSENT == ("createNonBlocking", "addImage")
    assert not (built & absent)
    expected_new = {
        "addNumber", "getNumber", "addSlider", "addDirectory", "addFile",
        "addImageChoice", "getImageChoice", "addCheckboxGroup",
        "addToSameRow", "addHelp", "setLocation", "getLocation",
        "enableYesNoCancel", "getYesNoCancel",
    }
    assert expected_new <= built

    with pytest.raises(NotTranscribed, match="Dialog\\.createNonBlocking"):
        Interpreter().run_with_argument('Dialog.createNonBlocking("t");', None)
    with pytest.raises(NotTranscribed, match="Dialog\\.addImage"):
        Interpreter().run_with_argument('Dialog.create("t"); Dialog.addImage("x.tif");', None)

    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('Dialog.create("t"); Dialog.noSuchMember();', None)
    assert "Unrecognized Dialog function" in caught.value.message


# -- 2. Dialog.addNumber (2-arg & 5-arg) + Dialog.getNumber -----------------------------


def test_dialog_add_number_and_get_number_defaults_via_stub_listener():
    seen = _install_stub_dialog_listener()
    logs = _run_macro(
        'Dialog.create("Numbers");'
        'Dialog.addNumber("Count", 10);'
        'Dialog.addNumber("Sigma", 1.5);'
        'Dialog.addNumber("Radius", 2.25, 2, 8, "um");'
        'Dialog.show();'
        'c = Dialog.getNumber();'
        's = Dialog.getNumber();'
        'r = Dialog.getNumber();'
        'print(c + "|" + s + "|" + r + "|" + (c * 2 + r));'
    )
    assert len(seen) == 1
    gd = seen[0]
    assert len(gd.number_field) == 3
    # 2-arg int -> 0 decimals, 6 cols -> 6-2=4; 2-arg float -> 3 decimals, 6 cols -> 4
    assert gd.default_text == ["10", "1.500", "2.25"]
    assert gd.number_field[0].columns == 4
    assert gd.number_field[2].columns == 6
    assert gd.cells[-2].kind == "Panel"
    assert gd.cells[-2].children[1].text == " um"
    assert logs == ["10|1.5|2.25|22.25"]


def test_dialog_add_number_and_get_number_macro_options_and_nan():
    _install_stub_dialog_listener()
    # With Macro.setOptions, show_dialog must NOT invoke show_listener.
    seen_when_macro: list = []
    generic_dialog.show_listener = lambda gd: seen_when_macro.append(gd)

    logs = _run_macro(
        'Dialog.create("Numbers");'
        'Dialog.addNumber("Count", 10);'
        'Dialog.addNumber("Radius", 2.25, 2, 8, "um");'
        'Dialog.addNumber("Bad", 1);'
        'Dialog.show();'
        'c = Dialog.getNumber();'
        'r = Dialog.getNumber();'
        'b = Dialog.getNumber();'
        'print(c + "|" + r + "|" + (b != b) + "|" + d2s(r * 3, 2));',
        options="count=42 radius=7.5 bad=notanumber",
    )
    assert seen_when_macro == []
    assert len(logs) == 2
    assert "Numeric value expected in run() function" in logs[0]
    assert logs[1] == "42|7.5|1|22.50"


# -- 3. Dialog.addSlider + Dialog.getNumber ----------------------------------------------


def test_dialog_add_slider_defaults_and_macro_options():
    seen = _install_stub_dialog_listener()
    logs_default = _run_macro(
        'Dialog.create("Sliders");'
        'Dialog.addSlider("Thresh", 0, 255, 128);'
        'Dialog.addSlider("Fine", 0.0, 4.0, 1.5);'
        'Dialog.addSlider("Gamma", 0.0, 5.0, 1.2, 0.1);'
        'Dialog.addSlider("ZeroStep", 0, 10, 4, 0);'
        'Dialog.show();'
        't = Dialog.getNumber();'
        'f = Dialog.getNumber();'
        'g = Dialog.getNumber();'
        'z = Dialog.getNumber();'
        'print(t + "|" + f + "|" + g + "|" + z);'
    )
    assert len(seen) == 1
    assert len(seen[0].slider) == 4
    assert logs_default == ["128|1.5|1.2|4"]

    logs_opts = _run_macro(
        'Dialog.create("Sliders");'
        'Dialog.addSlider("Thresh", 0, 255, 128);'
        'Dialog.addSlider("Gamma", 0.0, 5.0, 1.2, 0.1);'
        'Dialog.show();'
        'print(Dialog.getNumber() + "|" + Dialog.getNumber());',
        options="thresh=200 gamma=3.4",
    )
    assert logs_opts == ["200.0|3.4"]


# -- 4. Dialog.addDirectory + Dialog.addFile + Dialog.getString --------------------------


def test_dialog_add_directory_and_file_defaults_and_macro_options():
    seen = _install_stub_dialog_listener()
    logs_default = _run_macro(
        'Dialog.create("Paths");'
        'Dialog.addDirectory("Input Dir", "/data/run1");'
        'Dialog.addDirectory("Sized Dir", "/data/run2", 30);'
        'Dialog.addDirectory("ZeroCols", "/data/run3", 0);'
        'Dialog.addFile("Image File", "/data/run1/a.tif");'
        'Dialog.addFile("Sized File", "/data/run1/b.tif", 40);'
        'Dialog.show();'
        'print(Dialog.getString() + "|" + Dialog.getString() + "|" '
        '+ Dialog.getString() + "|" + Dialog.getString() + "|" + Dialog.getString());'
    )
    assert len(seen) == 1
    gd = seen[0]
    assert gd.string_field[0].columns == 25
    assert gd.string_field[1].columns == 30
    assert gd.string_field[2].columns == 25
    assert gd.string_field[3].columns == 25
    assert gd.string_field[4].columns == 40
    # addDirectory appends trailing separator; addFile leaves path verbatim.
    assert logs_default == [
        "/data/run1/|/data/run2/|/data/run3/|/data/run1/a.tif|/data/run1/b.tif"
    ]

    logs_opts = _run_macro(
        'Dialog.create("Paths");'
        'Dialog.addDirectory("Input Dir", "/data/run1");'
        'Dialog.addFile("Image File", "/data/run1/a.tif");'
        'Dialog.show();'
        'print(Dialog.getString() + "|" + Dialog.getString());',
        options="input=[/override/dir] image=[/override/file.ome.tif]",
    )
    assert logs_opts == ["/override/dir|/override/file.ome.tif"]


# -- 5. Dialog.addImageChoice + Dialog.getImageChoice ------------------------------------


def test_dialog_add_image_choice_and_get_image_choice():
    # Requires at least one open image.
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument(
            'Dialog.create("Imgs"); Dialog.addImageChoice("Img");', None
        )
    assert caught.value.message == "No images"

    imp_a = image_plus.ImagePlus("alpha.tif", np.zeros((4, 4), dtype=np.uint8), image_plus.GRAY8)
    imp_b = image_plus.ImagePlus("beta.tif", np.zeros((4, 4), dtype=np.uint8), image_plus.GRAY8)
    imp_c = image_plus.ImagePlus("gamma.tif", np.zeros((4, 4), dtype=np.uint8), image_plus.GRAY8)
    WindowManager.add_image(imp_a)
    WindowManager.add_image(imp_b)
    WindowManager.add_image(imp_c)

    _install_stub_dialog_listener()
    logs_default = _run_macro(
        'Dialog.create("Imgs");'
        'Dialog.addImageChoice("First");'
        'Dialog.addImageChoice("Second", "beta.tif");'
        'Dialog.addImageChoice("Fallback", "missing.tif");'
        'Dialog.show();'
        'print(Dialog.getImageChoice() + "|" + Dialog.getImageChoice() + "|" + Dialog.getImageChoice());'
    )
    assert logs_default == ["alpha.tif|beta.tif|alpha.tif"]

    logs_opts = _run_macro(
        'Dialog.create("Imgs");'
        'Dialog.addImageChoice("First");'
        'Dialog.addImageChoice("Second", "beta.tif");'
        'Dialog.show();'
        'print(Dialog.getImageChoice() + "|" + Dialog.getImageChoice());',
        options="first=gamma.tif second=alpha.tif",
    )
    assert logs_opts == ["gamma.tif|alpha.tif"]


# -- 6. Dialog.addCheckboxGroup + Dialog.getCheckbox -------------------------------------


def test_dialog_add_checkbox_group_defaults_macro_options_and_mismatch():
    _install_stub_dialog_listener()
    logs_default = _run_macro(
        'Dialog.create("Checks");'
        'Dialog.addString("Group Title:", "Channels", 16);'
        'labels = newArray("Red", "Green", "", "Blue");'
        'defaults = newArray(1, 0, 0, 1);'
        'Dialog.addCheckboxGroup(2, 2, labels, defaults);'
        'Dialog.show();'
        'print(Dialog.getString() + "|" + Dialog.getCheckbox() + "|" + Dialog.getCheckbox() + "|" + Dialog.getCheckbox());'
    )
    assert logs_default == ["Channels|1|0|1"]

    logs_opts = _run_macro(
        'Dialog.create("Checks");'
        'labels = newArray("Red", "Green", "Blue");'
        'defaults = newArray(0, 1, 0);'
        'Dialog.addCheckboxGroup(1, 3, labels, defaults);'
        'Dialog.show();'
        'print(Dialog.getCheckbox() + "|" + Dialog.getCheckbox() + "|" + Dialog.getCheckbox());',
        options="red blue",
    )
    assert logs_opts == ["1|0|1"]

    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument(
            'Dialog.create("Checks");'
            'Dialog.addCheckboxGroup(1, 2, newArray("A", "B"), newArray(1));',
            None,
        )
    assert "labels.length!=states.length" in caught.value.message


# -- 7. Dialog.addToSameRow, addHelp, setLocation, getLocation ---------------------------


def test_dialog_layout_helpers_help_and_location():
    seen = _install_stub_dialog_listener()
    logs = _run_macro(
        'Dialog.create("Layout");'
        'Dialog.getLocation(x0, y0);'
        'Dialog.setLocation(120, 240);'
        'Dialog.getLocation(x1, y1);'
        'Dialog.addHelp("https://imagej.net/ij/");'
        'Dialog.addNumber("Width", 10);'
        'Dialog.addToSameRow();'
        'Dialog.addString("Units", "px");'
        'Dialog.show();'
        'w = Dialog.getNumber();'
        'print(x0 + "," + y0 + "|" + x1 + "," + y1 + "|" + w + "|" + Dialog.getString());'
    )
    assert logs == ["0,0|120,240|10|px"]
    gd = seen[0]
    assert gd.help_url == "https://imagej.net/ij/"
    assert gd.location == (120, 240)
    assert gd.center_dialog is False
    assert gd.same_row_called is True
    # Width label+field and Units label+field share gridy == 0
    field_rows = {c.gridy for c in gd.cells if c.kind in ("Label", "TextField")}
    assert field_rows == {0}


# -- 8. Dialog.enableYesNoCancel + Dialog.getYesNoCancel ---------------------------------


def test_dialog_enable_yes_no_cancel_and_get_yes_no_cancel():
    # Yes
    seen_yes = _install_stub_dialog_listener(
        lambda gd: (setattr(gd, "was_oked", True), setattr(gd, "was_canceled", False))
    )
    logs_yes = _run_macro(
        'Dialog.create("Confirm");'
        'Dialog.addString("Action:", "Run analysis", 20);'
        'Dialog.enableYesNoCancel("Proceed", "Skip");'
        'Dialog.show();'
        'print(Dialog.getYesNoCancel());'
    )
    assert logs_yes == ["yes"]
    assert seen_yes[0].ok_label == "Proceed"
    assert seen_yes[0].no_label == "Skip"

    # No
    _install_stub_dialog_listener(
        lambda gd: (setattr(gd, "was_oked", False), setattr(gd, "was_canceled", False))
    )
    logs_no = _run_macro(
        'Dialog.create("Confirm");'
        'Dialog.addString("Action:", "Run analysis", 20);'
        'Dialog.enableYesNoCancel("Proceed", "Skip");'
        'Dialog.show();'
        'print(Dialog.getYesNoCancel());'
    )
    assert logs_no == ["no"]

    # Cancel aborts at Dialog.show()
    _install_stub_dialog_listener(
        lambda gd: (setattr(gd, "was_oked", False), setattr(gd, "was_canceled", True))
    )
    res_cancel = Macro_Runner().run_macro(
        'Dialog.create("Confirm");'
        'Dialog.addString("Action:", "Run analysis", 20);'
        'Dialog.enableYesNoCancel("Proceed", "Skip");'
        'Dialog.show();',
        "",
    )
    assert res_cancel == "[aborted]"

    # Macro options -> wasOKed() is true
    logs_macro = _run_macro(
        'Dialog.create("Confirm");'
        'Dialog.enableYesNoCancel("Proceed", "Skip");'
        'Dialog.show();'
        'print(Dialog.getYesNoCancel());',
        options=" ",
    )
    assert logs_macro == ["yes"]


# -- 9. Error handling before Dialog.create() and past-end getters -----------------------


@pytest.mark.parametrize("stmt", [
    'Dialog.addNumber("n", 1);',
    'Dialog.getNumber();',
    'Dialog.addSlider("s", 0, 10, 5);',
    'Dialog.addDirectory("d", "/tmp");',
    'Dialog.addFile("f", "/tmp/a.tif");',
    'Dialog.addImageChoice("i");',
    'Dialog.getImageChoice();',
    'Dialog.addCheckboxGroup(1, 1, newArray("A"), newArray(1));',
    'Dialog.addToSameRow();',
    'Dialog.addHelp("https://imagej.net");',
    'Dialog.setLocation(10, 20);',
    'Dialog.getLocation(x, y);',
    'Dialog.enableYesNoCancel("Y", "N");',
    'Dialog.getYesNoCancel();',
])
def test_dialog_member_before_create_raises_macro_error(stmt):
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument(stmt, None)
    assert caught.value.message == "No dialog created with Dialog.create()"


def test_dialog_get_number_and_get_image_choice_past_end_raise_dialog_error():
    imp = image_plus.ImagePlus("only.tif", np.zeros((4, 4), dtype=np.uint8), image_plus.GRAY8)
    WindowManager.add_image(imp)
    _install_stub_dialog_listener()

    with pytest.raises(MacroError) as caught_num:
        Interpreter().run_with_argument(
            'Dialog.create("t");'
            'Dialog.addNumber("Number Value:", 1, 0, 12, "px");'
            'Dialog.show();'
            'x = Dialog.getNumber();'
            'y = Dialog.getNumber();',
            None,
        )
    assert caught_num.value.message == "Dialog error"

    with pytest.raises(MacroError) as caught_img:
        Interpreter().run_with_argument(
            'Dialog.create("t");'
            'Dialog.addImageChoice("Selected Image:");'
            'Dialog.show();'
            'x = Dialog.getImageChoice();'
            'y = Dialog.getImageChoice();',
            None,
        )
    assert caught_img.value.message == "Dialog error"
