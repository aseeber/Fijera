"""Image-choice behavior through the pinned headless IJ1 macro interpreter."""

import sys

import pytest

pytestmark = pytest.mark.fiji_live


@pytest.fixture
def macro(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    from benchmarks import ij_conformance as runner

    def run(code, **opts):
        with runner.open_engine(core_only=True) as engine:
            result = runner.run_ij1_source("setBatchMode(true);\n" + code, tmp_path, engine, **opts)
        assert not runner._driver_errors(result), result
        assert "image-choice-ok" in result["patch"]
        return result

    return run


def test_choice_variables_and_bare_string_fallback(macro):
    # GenericDialog.java:1411-1424,1457-1473. The bare name suppresses
    # IJ.error but does not select the image named by the variable.
    result = macro("""
        newImage("base", "8-bit", 4, 4, 1);
        newImage("target", "8-bit", 4, 4, 1);
        newImage("17", "8-bit", 4, 4, 1);
        newImage("2.5", "8-bit", 4, 4, 1);
        newImage("unknownName", "8-bit", 4, 4, 1);
        chosen = "target";
        whole = 17;
        fraction = 2.5;
        call("ij.Macro.setOptions", "a=&chosen b=&whole c=&fraction d=&unknownName e=chosen");
        Dialog.create("Variables");
        Dialog.addImageChoice("A:", "base");
        Dialog.addImageChoice("B:", "base");
        Dialog.addImageChoice("C:", "base");
        Dialog.addImageChoice("D:", "base");
        Dialog.addImageChoice("E:", "base");
        Dialog.show();
        print("METRIC string=" + Dialog.getImageChoice());
        print("METRIC integer=" + Dialog.getImageChoice());
        print("METRIC decimal=" + Dialog.getImageChoice());
        print("METRIC stripped=" + Dialog.getImageChoice());
        print("METRIC bare=" + Dialog.getImageChoice());
    """)
    assert not result["err"], result
    assert result["metrics"] == {
        "string": "target", "integer": "17", "decimal": "2.5", "stripped": "unknownName", "bare": "base",
    }


_INVALID = """
    newImage("first", "8-bit", 4, 4, 1);
    newImage("second", "8-bit", 4, 4, 1);
    call("ij.Macro.setOptions", "source=&missing");
    Dialog.create("Open images");
    Dialog.addImageChoice("Source image:", "second");
    Dialog.addImageChoice("Other:");
    Dialog.show();
    print("METRIC selected=" + Dialog.getImageChoice());
    print("METRIC next=" + Dialog.getImageChoice());
"""
_MESSAGE = '"missing" is not a valid choice for "source"'


def test_invalid_choice_aborts_macro(macro):
    result = macro(_INVALID)
    assert result["ij_error_message"] == _MESSAGE
    assert "Macro canceled" in result["diag"]["exception"]
    assert result["diag"]["macro_abort_flag"]
    assert not result["metrics"]


def test_redirected_open_error_keeps_default_and_advances(macro):
    # IJ.java:845-853 exempts redirected Open/Reader errors from Macro.abort.
    # The harness must still record the IJ error even though the macro continued.
    result = macro(_INVALID, redirect_errors=True, fix_headless_tables=False)
    assert result["ij_error_message"] == _MESSAGE
    assert "Open images: " + _MESSAGE in result["stdout_lines"]
    assert result["err"] and not result["diag"]["exception"]
    assert result["metrics"] == {"selected": "second", "next": "first"}


def test_duplicate_titles_use_first_id_and_one_snapshot_per_dialog(macro):
    result = macro("""
        newImage("base", "8-bit", 4, 4, 1);
        newImage("same", "8-bit", 4, 4, 1);
        original = getImageID();
        newImage("other", "8-bit", 4, 4, 1);
        rename("same");
        call("ij.Macro.setOptions", "image=same");
        Dialog.create("Duplicates");
        Dialog.addImageChoice("Image:", "base");
        selectImage(original);
        rename("renamed");
        newImage("late", "8-bit", 4, 4, 1);
        Dialog.addImageChoice("Default:", "same");
        Dialog.addImageChoice("Added:", "late");
        Dialog.show();
        print("METRIC selected=" + Dialog.getImageChoice());
        print("METRIC original=" + Dialog.getImageChoice());
        print("METRIC fallback=" + Dialog.getImageChoice());
    """)
    assert not result["err"], result
    assert result["metrics"] == {"selected": "renamed", "original": "renamed", "fallback": "base"}


def test_closed_id_returns_empty_even_with_same_title_reopened(macro):
    # Functions.java:4160-4163 maps a missing ImagePlus to the empty string.
    result = macro("""
        newImage("base", "8-bit", 4, 4, 1);
        newImage("gone", "8-bit", 4, 4, 1);
        call("ij.Macro.setOptions", "image=gone");
        Dialog.create("Closed");
        Dialog.addImageChoice("Image:", "base");
        close();
        newImage("gone", "8-bit", 4, 4, 1);
        Dialog.show();
        print("METRIC selected=[" + Dialog.getImageChoice() + "]");
    """)
    assert not result["err"], result
    assert result["metrics"] == {"selected": "[]"}


def test_mixed_fields_share_one_label_sequence(macro):
    # GenericDialog.java:230-243. Every labelled field takes the next free key in add
    # order, whatever its type: name, name_0, name_1, ... "Mask image:" trims to the
    # prefix "mask". The options list name_2 and mask_0 first; each key is found by
    # name, not by position. getNextChoice (:1384-1399) resolves &pick unchecked.
    result = macro("""
        newImage("alpha", "8-bit", 4, 4, 1);
        newImage("beta", "8-bit", 4, 4, 1);
        newImage("gamma", "8-bit", 4, 4, 1);
        pick = "gamma";
        call("ij.Macro.setOptions", "name_2=7 mask_0=slow mode=fast image=beta name=hello "
            + "name_0=gamma name_1 mode_0=&pick mask=alpha name_3=9 name_4=right");
        Dialog.create("Mixed");
        Dialog.addChoice("Mode:", newArray("slow", "fast"), "slow");
        Dialog.addImageChoice("Image:", "alpha");
        Dialog.addString("Name:", "x");
        Dialog.addImageChoice("Name:", "alpha");
        Dialog.addCheckbox("Name", false);
        Dialog.addNumber("Name:", 1);
        Dialog.addChoice("Mode", newArray("slow", "fast"), "slow");
        Dialog.addImageChoice("Mask image:", "gamma");
        Dialog.addChoice("Mask:", newArray("fast", "slow"), "fast");
        Dialog.addSlider("Name", 0, 10, 5);
        Dialog.addRadioButtonGroup("Name", newArray("left", "right"), 1, 2, "left");
        Dialog.addNumber("Untouched:", 3);
        Dialog.show();
        print("METRIC mode=" + Dialog.getChoice());
        print("METRIC image=" + Dialog.getImageChoice());
        print("METRIC name=" + Dialog.getString());
        print("METRIC name_0=" + Dialog.getImageChoice());
        print("METRIC name_1=" + Dialog.getCheckbox());
        print("METRIC name_2=" + Dialog.getNumber());
        print("METRIC mode_0=" + Dialog.getChoice());
        print("METRIC mask=" + Dialog.getImageChoice());
        print("METRIC mask_0=" + Dialog.getChoice());
        print("METRIC name_3=" + Dialog.getNumber());
        print("METRIC name_4=" + Dialog.getRadioButton());
        print("METRIC untouched=" + Dialog.getNumber());
    """)
    assert not result["err"], result
    # Functions.java:4151-4153 returns ""+getNextNumber(), so numbers read "7.0".
    assert result["metrics"] == {
        "mode": "fast", "image": "beta", "name": "hello", "name_0": "gamma", "name_1": "1", "name_2": "7.0",
        "mode_0": "gamma", "mask": "alpha", "mask_0": "slow", "name_3": "9.0", "name_4": "right",
        "untouched": "3.0",
    }


def test_choice_and_image_choice_share_one_index(macro):
    # GenericDialog.java:429-432,771. Plain and image popups sit in one Vector, so
    # reading them out of order reads each other's slot, as IJ1 does.
    result = macro("""
        newImage("alpha", "8-bit", 4, 4, 1);
        newImage("beta", "8-bit", 4, 4, 1);
        call("ij.Macro.setOptions", "mode=slow image=beta");
        Dialog.create("Order");
        Dialog.addChoice("Mode:", newArray("slow", "fast"), "fast");
        Dialog.addImageChoice("Image:", "alpha");
        Dialog.show();
        print("METRIC first=" + Dialog.getImageChoice());
        print("METRIC second=" + Dialog.getChoice());
    """)
    assert not result["err"], result
    assert result["metrics"] == {"first": "alpha", "second": "beta"}


def test_mixed_invalid_choices_name_the_allocated_label(macro):
    # A plain getChoice returns an invalid item unchecked (:1384-1399); an image
    # choice validates (:1414-1421) and names the de-duplicated key in its error.
    result = macro("""
        newImage("alpha", "8-bit", 4, 4, 1);
        newImage("beta", "8-bit", 4, 4, 1);
        pick = "beta";
        num = 2;
        call("ij.Macro.setOptions", "mode=bogus mode_0=&num source=&pick source_0=&missing");
        Dialog.create("Invalid");
        Dialog.addChoice("Mode:", newArray("slow", "fast"));
        Dialog.addChoice("Mode:", newArray("1", "2"));
        Dialog.addImageChoice("Source:");
        Dialog.addImageChoice("Source:");
        Dialog.show();
        print("METRIC mode=" + Dialog.getChoice());
        print("METRIC mode_0=" + Dialog.getChoice());
        print("METRIC source=" + Dialog.getImageChoice());
        print("METRIC source_0=" + Dialog.getImageChoice());
    """)
    assert result["ij_error_message"] == '"missing" is not a valid choice for "source_0"'
    assert "Macro canceled" in result["diag"]["exception"]
    assert result["metrics"] == {"mode": "bogus", "mode_0": "2", "source": "beta"}


def test_java_dialog_text_areas_choice_index_and_listener(macro):
    # Text areas take no label (:828-851), so the second "Mode" is still mode_0.
    # getNextChoiceIndex and getNextImage share the index, and showDialog resets it
    # after the DialogListener has read the popups once.
    result = macro("""
        newImage("alpha", "8-bit", 4, 4, 1);
        newImage("beta", "8-bit", 4, 4, 1);
        call("ij.Macro.setOptions", "mode=fast mode_0=beta text1=[typed] size=4");
        s = eval("js", ""
            + "var gd = new Packages.ij.gui.GenericDialog('JS');"
            + "gd.addChoice('Mode:', ['slow', 'fast'], 'slow');"
            + "gd.addTextAreas('one', 'two', 3, 10);"
            + "gd.addImageChoice('Mode', 'alpha');"
            + "gd.addNumericField('Size:', 2, 0);"
            + "var seen = [];"
            + "gd.addDialogListener(new Packages.ij.gui.DialogListener({dialogItemChanged: function (g, e) {"
            + "  seen.push(g.getNextChoice()); seen.push(g.getNextImage().getTitle()); return true; }}));"
            + "gd.showDialog();"
            + "var a = gd.getNextChoiceIndex(); var t1 = gd.getNextText(); var t2 = gd.getNextText();"
            + "var im = gd.getNextImage().getTitle(); var n = gd.getNextNumber();"
            + "[a, t1, t2, im, n, seen.join('/')].join(',');");
        print("METRIC js=" + s);
    """)
    assert not result["err"], result
    assert result["metrics"] == {"js": "1,typed,two,beta,4,fast/beta"}


def test_no_images_errors_before_adding_choice(macro):
    result = macro("""
        call("ij.Macro.setOptions", "image=gone");
        Dialog.create("Empty");
        Dialog.addImageChoice("Image:");
        print("METRIC continued=1");
    """)
    assert result["err"] and "No images" in "\n".join(result["error_reasons"]), result
    assert not result["metrics"]
