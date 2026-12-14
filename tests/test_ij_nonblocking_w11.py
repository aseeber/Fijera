"""Option-driven dialogs and their negative controls on the pinned headless IJ1 jars."""
import sys

import pytest

from benchmarks.ij_conformance_diagnostics import analyze_raw_report

pytestmark = pytest.mark.fiji_live


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    from benchmarks import ij_conformance

    return ij_conformance


@pytest.fixture
def probe(tmp_path, runner):
    def run(code, **flags):
        with runner.open_engine(core_only=True) as engine:
            result = runner.run_ij1_source("setBatchMode(true);\n" + code, tmp_path, engine, **flags)
        assert not runner._driver_errors(result), result
        return result

    return run


_OPTIONS = 'call("ij.Macro.setOptions", "gate_tag=CD45_High min_mean=195 method=Otsu include_edges");'
_DIALOG = """
    Dialog.createNonBlocking("Cell " + "Gating");
    Dialog.addString("Gate_Tag:", "DefaultGate");
    Dialog.addNumber("Min_Mean:", 150);
    Dialog.addChoice("Method:", newArray("Default", "Otsu", "Triangle"), "Default");
    Dialog.addCheckbox("Include_Edges", false);
    Dialog.show();
    print("METRIC tag=" + Dialog.getString());
    print("METRIC mean=" + Dialog.getNumber());
    print("METRIC method=" + Dialog.getChoice());
    print("METRIC edges=" + Dialog.getCheckbox());
"""


def test_nonblocking_options_without_image_or_table_hooks(probe):
    result = probe(_OPTIONS + _DIALOG, fix_hgd_image=False, fix_results_window=False)
    assert "nonblocking-ok" in result["patch"]
    assert "image-choice" not in result["patch"] and "tables=" not in result["patch"]
    assert not result["err"], result
    assert result["metrics"] == {"tag": "CD45_High", "mean": "195.0", "method": "Otsu", "edges": "1"}


@pytest.mark.parametrize(("options", "enabled"), [(_OPTIONS, False), ("", True)])
def test_original_constructor_when_disabled_or_without_macro_options(probe, options, enabled):
    result = probe(options + _DIALOG, fix_hgd_nonblocking=enabled)
    assert ("nonblocking-ok" in result["patch"]) is enabled
    assert "dir-field-ok" in result["patch"]
    assert "VerifyError" in result["err"], result
    assert not result["metrics"]


def test_directory_registration_without_checkbox_or_text_hooks(probe):
    result = probe("""
        call("ij.Macro.setOptions", "dir=[input frames/] filter=frame count=3");
        Dialog.create("Import Image Sequence");
        Dialog.addDirectory("Dir:", "");
        Dialog.addString("Filter:", "");
        Dialog.addString("Count:", "---");
        Dialog.addDirectory("Fallback:", "some/path");
        Dialog.show();
        print("METRIC dir=" + Dialog.getString());
        print("METRIC filter=" + Dialog.getString());
        print("METRIC count=" + Dialog.getString());
        print("METRIC fallback=" + Dialog.getString());
    """, fix_hgd=False, fix_hgd_text=False)
    assert "dir-field-ok" in result["patch"]
    assert "null-label" not in result["patch"] and "text-areas" not in result["patch"]
    assert not result["err"], result
    assert result["metrics"] == {
        "dir": "input frames/", "filter": "frame", "count": "3", "fallback": "some/path/",
    }


_GATING = "62_nonblocking_dialog_cell_gating"
_VERSION = "79_string_format_checksum_ij_utils"
_FOLDER = "157_folder_opener_mixed_depth_stack"


def test_folder_opener_exhausts_strings_without_directory_hook(runner, probe, tmp_path):
    spec = next(s for s in runner.load_specs() if s.id == _FOLDER)
    spec.setup(tmp_path)
    result = probe(spec.ijm, fix_hgd_dir_field=False)
    assert "dir-field" not in result["patch"] and "nonblocking-ok" in result["patch"]
    assert "IndexOutOfBoundsException: Index: 2, Size: 2" in "\n".join(result["error_reasons"]), result


def test_gating_selection_needs_the_table_selection_hook(runner, probe, tmp_path):
    # The control: without the emulated TextWindow, Functions.setSelection finds no
    # frame titled "GatedCells" and errors at :7351, as it did before the hook.
    spec = next(s for s in runner.load_specs() if s.id == _GATING)
    spec.setup(tmp_path)
    result = probe(spec.ijm, fix_table_selection=False)
    assert "lifecycle-ok" in result["patch"] and "selection-ok" not in result["patch"]
    assert '"GatedCells" table not found' in "\n".join(result["error_reasons"]), result
    assert "setSelection" in result["stderr"], result


def test_dialog_corpus_preserves_table_and_version_failures(runner):
    specs = {s.id: s for s in runner.load_specs()}
    with runner.open_engine(core_only=True) as engine:
        rows = runner.run_specs([specs[_GATING], specs[_VERSION], specs[_FOLDER]], engine, workers=2)
    for row in rows:
        assert "dir-field-ok" in row["ij1_patch"] and "nonblocking-ok" in row["ij1_patch"]
        assert "lifecycle-ok,selection-ok" in row["ij1_patch"]
        assert "rw=results-window-sync-ok" in row["ij1_patch"]
        assert "FAILED" not in row["ij1_patch"]
    gating, version, folder = rows
    assert gating["classification"] == "MATCH_EXACT" and gating["n_shared_metrics"] == 8
    assert gating["ij1_metrics"] == {
        "gate_tag": "CD45_High", "min_mean": "195.0", "method": "Otsu", "include_edges": "1",
        "total_cells": "5", "gated_rows": "4", "sel_start": "0", "sel_end": "2",
    }
    assert version["classification"] == "DIVERGENCE_BUG"
    assert version["ij1_metrics"]["nb_tag"] == "QC_OK"
    assert version["n_shared_metrics"] == 7 and version["n_diff_abs"] == 1
    assert version["diff_detail"] == ["ver_ok: py=1 ij1=0 (abs=1, rel=100.0000%)"]
    assert folder["classification"] == "MATCH_EXACT" and folder["n_shared_metrics"] == 5
    cases = analyze_raw_report({"rows": rows})["diagnostics"]["cases"]
    assert [case["status"] for case in cases] == ["runtime_version_check"]
