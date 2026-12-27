"""Tests for tools/macro_flag_reach.py (#207 call-graph reachability & check_clauses)."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

TOOLS = pathlib.Path(__file__).resolve().parent.parent / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import macro_flag_reach as mfr
import mechanism_reach as mr


def _write_java(root: pathlib.Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _planted_tree(tmp_path: pathlib.Path) -> tuple[pathlib.Path, set[str], int, list[dict[str, str]]]:
    ij_root = tmp_path / "ImageJ-1.54p"
    _write_java(
        ij_root,
        "ij/IJ.java",
        """package ij;
public class IJ {
    public static boolean isMacro() { return false; }
    public static boolean macroRunning() { return false; }
}
""",
    )
    _write_java(
        ij_root,
        "ij/gui/NonBlockingGenericDialog.java",
        """package ij.gui;
import ij.IJ;
public class NonBlockingGenericDialog {
    public void showDialog() {
        if (IJ.isMacro()) return;
    }
}
""",
    )
    _write_java(
        ij_root,
        "ij/gui/ImageWindow.java",
        """package ij.gui;
import ij.IJ;
public class ImageWindow {
    public void close() {
        if (IJ.macroRunning()) return;
    }
}
""",
    )
    _write_java(
        ij_root,
        "ij/plugin/DirectRunner.java",
        """package ij.plugin;
import ij.IJ;
public class DirectRunner {
    // IJ.isMacro() comment mention
    public void run(String arg) {
        if (arg.equals("go") && IJ.isMacro()) return;
    }
}
""",
    )
    _write_java(
        ij_root,
        "ij/plugin/CollabRunner.java",
        """package ij.plugin;
import ij.IJ;
import ij.gui.ImageWindow;
public class CollabRunner {
    public void run(String arg) {
        if (arg.equals("close")) new ImageWindow().close();
        else if (arg.equals("dead")) deadBranch();
    }
    void deadBranch() {
        if (IJ.isMacro()) return;
    }
}
""",
    )
    _write_java(
        ij_root,
        "ij/plugin/DialogRunner.java",
        """package ij.plugin;
import ij.gui.NonBlockingGenericDialog;
public class DialogRunner {
    public void run(String arg) {
        new NonBlockingGenericDialog().showDialog();
    }
}
""",
    )
    files, sites = mfr.scan_flag_readers(ij_root)
    rows = [
        {"label": "Direct", "klass": "ij.plugin.DirectRunner", "arg": "go"},
        {"label": "Collab", "klass": "ij.plugin.CollabRunner", "arg": "close"},
    ]
    return ij_root, files, sites, rows


def test_real_ij1_reachability_and_pins_when_present():
    if not (mfr.IJ_ROOT / "ij").is_dir():
        pytest.skip("build/ij1src/ImageJ-1.54p/ij not unpacked")
    data = mfr.analyze()
    assert data["files"] == 71
    assert data["sites"] == (175, 174, 1)
    assert data["corpus_rows"] == 132
    assert data["reachable"] == 132
    assert data["unreachable"] == []
    assert data["depth_hist"] == {0: 65, 1: 48, 2: 12, 3: 3, 4: 2, 5: 1, 6: 1}
    assert data["own_class_split"] == (114, 18)
    assert data["watched_keys"] == {
        "NonBlockingGenericDialog": 0,
        "ImageWindow": 131,
        "ImagePlus": 131,
        "GUI": 1,
        "MacroInstaller": 131,
    }
    assert data["nbgd_187_overlap"] == ()
    assert data["outside_132"] == {"eligible": 290, "reachable": 290}
    assert mfr.findings() == []


def test_every_findings_clause_fires_on_planted_mutants(tmp_path):
    ij_root, files, sites, rows = _planted_tree(tmp_path)
    tree = mr.Tree(ij_root / "ij")
    baseline = mfr.analyze(
        ij_root=ij_root,
        files=files,
        sites=sites,
        rows=rows,
        tree=tree,
        include_outside=False,
    )
    baseline_pins = {
        "files": 4,
        "sites": (5, 4, 1),
        "corpus_rows": 2,
        "reachable": 2,
        "depth_hist": {0: 1, 1: 1},
        "own_class_split": (1, 1),
        "watched_keys": {
            "NonBlockingGenericDialog": 0,
            "ImageWindow": 1,
            "ImagePlus": 0,
            "GUI": 0,
            "MacroInstaller": 0,
        },
        "nbgd_187_overlap": (),
    }
    assert mfr.findings(report=baseline, pins=baseline_pins) == []

    # 1. file_count
    bad_files = mfr.findings(
        ij_root=ij_root,
        files=files - {"ij/plugin/DirectRunner.java"},
        sites=sites,
        rows=rows,
        tree=tree,
        pins=baseline_pins,
    )
    assert any(item.startswith("file_count:") for item in bad_files)

    # 2. site_count
    bad_sites = mfr.findings(
        ij_root=ij_root,
        files=files,
        sites=sites + 1,
        rows=rows,
        tree=tree,
        pins=baseline_pins,
    )
    assert any(item.startswith("site_count:") for item in bad_sites)

    # 3. corpus_count + 4. unreachable (unreachable row in CollabRunner arg='other')
    rows_unreach = [
        *rows,
        {"label": "Unreach", "klass": "ij.plugin.CollabRunner", "arg": "other"},
    ]
    bad_unreach = mfr.findings(
        ij_root=ij_root,
        files=files,
        sites=sites,
        rows=rows_unreach,
        tree=tree,
        pins=baseline_pins,
    )
    assert any(item.startswith("corpus_count:") for item in bad_unreach)
    assert any(item.startswith("unreachable:") for item in bad_unreach)

    # 5. depth_hist + 6. own_class_split + 7. watched_keys (both rows own-class -> shifts split & depth)
    rows_shifted = [
        {"label": "Direct", "klass": "ij.plugin.DirectRunner", "arg": "go"},
        {"label": "Direct2", "klass": "ij.plugin.DirectRunner", "arg": "go"},
    ]
    bad_shifted = mfr.findings(
        ij_root=ij_root,
        files=files,
        sites=sites,
        rows=rows_shifted,
        tree=tree,
        pins=baseline_pins,
    )
    assert any(item.startswith("depth_hist:") for item in bad_shifted)
    assert any(item.startswith("own_class_split:") for item in bad_shifted)
    assert any(item.startswith("watched_keys:") for item in bad_shifted)

    # 8. nbgd_187_overlap (a #187 row hitting NonBlockingGenericDialog.showDialog)
    rows_187_hit = [
        {"label": "Plot Lanes", "klass": "ij.plugin.DialogRunner", "arg": ""},
        {"label": "Collab", "klass": "ij.plugin.CollabRunner", "arg": "close"},
    ]
    bad_overlap = mfr.findings(
        ij_root=ij_root,
        files=files,
        sites=sites,
        rows=rows_187_hit,
        tree=tree,
        pins=baseline_pins,
    )
    assert any(item.startswith("nbgd_187_overlap:") for item in bad_overlap)


def test_declines_when_ij1_tree_absent(tmp_path, capsys):
    rc = mfr.check(ij_root=tmp_path / "missing")
    assert rc == 0
    out = capsys.readouterr().out
    assert out.startswith("DECLINED tree:")


def test_cli_check_and_json_and_text(capsys):
    if not (mfr.IJ_ROOT / "ij").is_dir():
        pytest.skip("build/ij1src/ImageJ-1.54p/ij not unpacked")
    assert mfr.main(["--check"]) == 0
    assert "0 finding(s)" in capsys.readouterr().out

    assert mfr.main(["--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["corpus_rows"] == 132

    assert mfr.main([]) == 0
    assert "#207 Macro-flag reachability" in capsys.readouterr().out
