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

    def tags(items: list[str]) -> set[str]:
        return {item.split(":", 1)[0] for item in items}

    # 1. file_count (single-clause isolation)
    assert tags(
        mfr.findings(report={**baseline, "files": int(baseline["files"]) - 1}, pins=baseline_pins)
    ) == {"file_count"}

    # 2. site_count (single-clause isolation via real scan input)
    assert tags(
        mfr.findings(
            ij_root=ij_root,
            files=files,
            sites=sites + 1,
            rows=rows,
            tree=tree,
            pins=baseline_pins,
        )
    ) == {"site_count"}

    # 3. corpus_count (single-clause isolation)
    assert tags(
        mfr.findings(
            report={**baseline, "corpus_rows": int(baseline["corpus_rows"]) + 1},
            pins=baseline_pins,
        )
    ) == {"corpus_count"}

    # 4. unreachable (single-clause isolation via real walk on unreachable arg='other')
    rows_unreach = [
        rows[0],
        {"label": "Unreach", "klass": "ij.plugin.CollabRunner", "arg": "other"},
    ]
    unreach_pins = {
        **baseline_pins,
        "depth_hist": {0: 1},
        "own_class_split": (1, 0),
        "watched_keys": {**baseline_pins["watched_keys"], "ImageWindow": 0},
    }
    assert tags(
        mfr.findings(
            ij_root=ij_root,
            files=files,
            sites=sites,
            rows=rows_unreach,
            tree=tree,
            pins=unreach_pins,
        )
    ) == {"unreachable"}

    # 5. depth_hist (single-clause isolation)
    assert tags(
        mfr.findings(report={**baseline, "depth_hist": {0: 2}}, pins=baseline_pins)
    ) == {"depth_hist"}

    # 6. own_class_split (single-clause isolation)
    assert tags(
        mfr.findings(report={**baseline, "own_class_split": (2, 0)}, pins=baseline_pins)
    ) == {"own_class_split"}

    # 7. watched_keys (single-clause isolation)
    assert tags(
        mfr.findings(
            report={
                **baseline,
                "watched_keys": {**baseline["watched_keys"], "GUI": 1},
            },
            pins=baseline_pins,
        )
    ) == {"watched_keys"}

    # 8. nbgd_187_overlap (single-clause isolation via real walk on #187 row)
    rows_187_hit = [
        {"label": "Plot Lanes", "klass": "ij.plugin.DialogRunner", "arg": ""},
        rows[1],
    ]
    overlap_pins = {
        **baseline_pins,
        "depth_hist": {1: 2},
        "own_class_split": (0, 2),
        "watched_keys": {
            **baseline_pins["watched_keys"],
            "NonBlockingGenericDialog": 1,
        },
    }
    assert tags(
        mfr.findings(
            ij_root=ij_root,
            files=files,
            sites=sites,
            rows=rows_187_hit,
            tree=tree,
            pins=overlap_pins,
        )
    ) == {"nbgd_187_overlap"}


def test_declines_when_ij1_tree_absent(tmp_path, capsys):
    rc = mfr.check(ij_root=tmp_path / "missing")
    assert rc == 0
    out = capsys.readouterr().out
    assert out.startswith("DECLINED tree:")


def test_check_sweep_accepts_declines_without_errors():
    import check_sweep as cs

    spec = cs.declines().get("macro_flag_reach")
    assert spec == {"tree": "no ij1 source tree at build/ij1src -- unpack build/ij1src/ij154p.tar.gz"}

    simulated_rows = [
        {
            "tool": path.stem,
            "outcome": "green",
            "exit": 0,
            "seconds": 0.1,
            "tail": "",
            "declined": ("tree",) if path.stem == "macro_flag_reach" else (),
        }
        for path in cs.population()
    ]
    sweep_bad = [
        item for item in cs.findings(simulated_rows) if "macro_flag_reach" in item
    ]
    assert sweep_bad == []


def test_cli_check_negative_on_finding(monkeypatch, capsys):
    if not (mfr.IJ_ROOT / "ij").is_dir():
        pytest.skip("build/ij1src/ImageJ-1.54p/ij not unpacked")
    monkeypatch.setitem(mfr.PINS, "files", -1)
    assert mfr.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert "1 finding(s)" in out
    assert "file_count:" in out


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
