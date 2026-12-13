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


def test_no_images_errors_before_adding_choice(macro):
    result = macro("""
        call("ij.Macro.setOptions", "image=gone");
        Dialog.create("Empty");
        Dialog.addImageChoice("Image:");
        print("METRIC continued=1");
    """)
    assert result["err"] and "No images" in "\n".join(result["error_reasons"]), result
    assert not result["metrics"]
