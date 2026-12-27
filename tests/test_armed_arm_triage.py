"""Tests for tools/armed_arm_triage.py (#205 offline partition & design answers)."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

TOOLS = pathlib.Path(__file__).resolve().parent.parent / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import armed_arm_triage as aat
import mechanism_reach as mr


def _write_java(root: pathlib.Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_real_ij1_source_partition_if_present():
    if not aat.IJ_SRC.is_dir():
        pytest.skip("build/ij1src/ImageJ-1.54p/ij not unpacked")
    summary = aat.analyze()
    assert summary["total"] == 20
    assert summary["source_unavailable"] == []
    assert summary["counts"] == {
        "already-answered-by-image-census": 2,
        "options-string-only": 12,
        "precondition-needed": 6,
    }
    assert summary["buckets"]["already-answered-by-image-census"] == [
        "Properties... ",
        "Stop Animation",
    ]
    assert summary["buckets"]["precondition-needed"] == [
        "Hyperstack to Stack",
        "Measure Overlay",
        "Original Scale",
        "Paste",
        "Reset",
        "View 100%",
    ]
    assert len(summary["buckets"]["options-string-only"]) == 12
    assert summary["design_answers"]["q4_partition_counts"] == summary["counts"]


def test_planted_tree_partitions_all_three_buckets(tmp_path):
    ij_src = tmp_path / "ij"
    _write_java(
        ij_src,
        "gui/GenericDialog.java",
        """package ij.gui;
public class GenericDialog {
    public GenericDialog(String title) {}
    public void showDialog() {}
}
""",
    )
    _write_java(
        ij_src,
        "IJ.java",
        """package ij;
public class IJ {
    public static String runMacroFile(String name, String arg) { return ""; }
}
""",
    )
    _write_java(
        ij_src,
        "plugin/DemoPlugIn.java",
        """package ij.plugin;
import ij.IJ;
import ij.gui.GenericDialog;
public class DemoPlugIn {
    public void run(String arg) {
        if (arg.equals("gd")) doDialog();
        else if (arg.equals("macro")) doMacro();
        else if (arg.equals("pre")) doPrecondition();
        else if (arg.equals("ic")) doCensus();
    }
    void doDialog() {
        GenericDialog gd = new GenericDialog("Demo");
        gd.showDialog();
    }
    void doMacro() {
        IJ.runMacroFile("ij.jar:FakeSearch", "");
    }
    void doPrecondition() {}
    void doCensus() {}
}
""",
    )
    macros_dir = ij_src / "macros"
    macros_dir.mkdir(parents=True, exist_ok=True)
    (macros_dir / "FakeSearch.txt").write_text('Dialog.create("Fake");\n', encoding="utf-8")

    tree = mr.Tree(ij_src)
    labels = ("ViaGD", "ViaMacro", "NeedsPre", "InCensus")
    rulings = {
        lbl: ("identity arm", "sub", "DemoPlugIn.java:1", "discharge", "why")
        for lbl in labels
    }
    effects_rows = [
        {"label": "ViaGD", "klass": "ij.plugin.DemoPlugIn", "arg": "gd"},
        {"label": "ViaMacro", "klass": "ij.plugin.DemoPlugIn", "arg": "macro"},
        {"label": "NeedsPre", "klass": "ij.plugin.DemoPlugIn", "arg": "pre"},
        {"label": "InCensus", "klass": "ij.plugin.DemoPlugIn", "arg": "ic"},
    ]
    summary = aat.analyze(
        labels=labels,
        ij_src=ij_src,
        tree=tree,
        rulings=rulings,
        effects_rows=effects_rows,
        image_census_labels={"InCensus"},
        options_census_labels={"ViaGD"},
    )
    assert summary["counts"] == {
        "already-answered-by-image-census": 1,
        "options-string-only": 2,
        "precondition-needed": 1,
    }
    assert summary["buckets"]["already-answered-by-image-census"] == ["InCensus"]
    assert summary["buckets"]["options-string-only"] == ["ViaGD", "ViaMacro"]
    assert summary["buckets"]["precondition-needed"] == ["NeedsPre"]


def test_missing_ij_src_falls_back_gracefully(tmp_path):
    summary = aat.analyze(
        labels=("Properties... ", "Calibrate..."),
        ij_src=tmp_path / "absent",
        tree=None,
    )
    assert summary["buckets"]["already-answered-by-image-census"] == ["Properties... "]
    assert summary["source_unavailable"] == ["Calibrate..."]
    assert summary["counts"]["source-unavailable"] == 1


def test_cli_json_and_text_outputs(capsys):
    assert aat.main(["--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total"] == 20
    assert "design_answers" in payload

    assert aat.main([]) == 0
    text = capsys.readouterr().out
    assert "#205 Armed-Arm Triage" in text
    assert "q4_partition_counts" in text
