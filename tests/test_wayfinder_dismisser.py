"""Regression tests for tools/command_effects.js pure-JS dialog dismisser logic (#187).

Extracts ``path``, ``CANCEL_ORDER``, ``findButton``, ``describe``, and
``HIDE_ON_SWEEP_THREAD`` verbatim from ``tools/command_effects.js`` and executes them
under headless Nashorn ``jjs`` (``-J-Djava.awt.headless=true``) with an isolated
``user.home``. Never launches Fiji or opens an AWT window.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
EFFECTS_JS = REPO / "tools" / "command_effects.js"


def _find_jjs() -> pathlib.Path | None:
    which = shutil.which("jjs")
    if which:
        return pathlib.Path(which)
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        for name in ("jjs.exe", "jjs"):
            cand = pathlib.Path(java_home) / "bin" / name
            if cand.is_file():
                return cand
    src = str(REPO / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    try:
        from pyfiji.bench_core import DEFAULT_JJS

        cand = pathlib.Path(DEFAULT_JJS)
        if cand.is_file():
            return cand
    except Exception:
        pass
    fiji_java = pathlib.Path("C:/Utility/Fiji.app/java")
    if fiji_java.is_dir():
        for cand in sorted(fiji_java.rglob("jjs.exe")):
            if cand.is_file():
                return cand
    return None


def _extract_js_block(text: str, start_anchor: str) -> str:
    idx = text.find(start_anchor)
    assert idx != -1, f"missing anchor {start_anchor!r} in {EFFECTS_JS}"
    brace_open = text.find("{", idx)
    assert brace_open != -1, f"missing opening brace for {start_anchor!r}"
    depth = 0
    for pos in range(brace_open, len(text)):
        ch = text[pos]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[idx : pos + 1]
    raise AssertionError(f"unterminated block for {start_anchor!r}")


def _extract_dismisser_snippets(text: str) -> dict[str, str]:
    m_cancel = re.search(r"var CANCEL_ORDER\s*=\s*\[[^\]]+\];", text)
    assert m_cancel is not None, "missing CANCEL_ORDER in command_effects.js"
    m_hide = re.search(r"var HIDE_ON_SWEEP_THREAD\s*=\s*(?:true|false);", text)
    assert m_hide is not None, "missing HIDE_ON_SWEEP_THREAD in command_effects.js"
    return {
        "collapsed": "var collapsed = 0;",
        "path": _extract_js_block(text, "function path(s)"),
        "cancel_order": m_cancel.group(0),
        "find_button": _extract_js_block(text, "function findButton(c, want)"),
        "describe": _extract_js_block(text, "function describe(w)"),
        "hide_flag": m_hide.group(0),
    }


def _run_jjs_harness(tmp_path: pathlib.Path, probe_js: str) -> dict:
    jjs = _find_jjs()
    if jjs is None:
        pytest.skip("jjs binary not available in this environment")
    snippets = _extract_dismisser_snippets(EFFECTS_JS.read_text(encoding="utf-8"))
    harness = "\n".join(
        [
            'var AwtButton = Java.type("java.awt.Button");',
            'var Container = Java.type("java.awt.Container");',
            'var JButton = Java.type("javax.swing.JButton");',
            'var JPanel = Java.type("javax.swing.JPanel");',
            'var JInternalFrame = Java.type("javax.swing.JInternalFrame");',
            'var W = "X:/work/tmp";',
            'var PRIS = "X:/work/pristine";',
            'var OUT = "X:/work/out";',
            'var REPO = "X:/work/repo";',
            'var FIJI_DIR = "X:/work/fiji";',
            'var HOME = "X:/fakehome";',
            snippets["collapsed"],
            snippets["path"],
            snippets["cancel_order"],
            snippets["find_button"],
            snippets["describe"],
            snippets["hide_flag"],
            probe_js,
        ]
    )
    script = tmp_path / "dismisser_probe.js"
    script.write_text(harness, encoding="utf-8")
    proc = subprocess.run(
        [
            str(jjs),
            "-J-Djava.awt.headless=true",
            f"-J-Duser.home={tmp_path}",
            str(script),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, (
        f"jjs exited {proc.returncode}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_command_effects_js_keeps_hide_off_sweep_thread():
    text = EFFECTS_JS.read_text(encoding="utf-8")
    snippets = _extract_dismisser_snippets(text)
    assert snippets["hide_flag"] == "var HIDE_ON_SWEEP_THREAD = false;"
    hide_fn = _extract_js_block(text, "function hideDialog(w)")
    assert "if (HIDE_ON_SWEEP_THREAD)" in hide_fn
    assert "EventQueue.invokeLater" in hide_fn


def test_dismisser_cancel_order_and_hide_flag_via_jjs(tmp_path):
    probe = """
    var res = {
        hideOnSweepThread: HIDE_ON_SWEEP_THREAD,
        cancelOrder: CANCEL_ORDER
    };
    print(JSON.stringify(res));
    """
    out = _run_jjs_harness(tmp_path, probe)
    assert out["hideOnSweepThread"] is False
    assert out["cancelOrder"] == ["cancel", "don't save", "no", "ok", "yes", "close"]


def test_find_button_matches_nested_swing_buttons_and_skips_null_labels(tmp_path):
    probe = """
    var root = new JPanel();
    var nested = new JPanel();
    var nullBtn = new JButton();
    var okBtn = new JButton("  OK  ");
    var cancelBtn = new JButton(" Cancel ");
    nested.add(nullBtn);
    nested.add(okBtn);
    root.add(nested);
    root.add(cancelBtn);

    var chosen = null;
    for (var i = 0; i < CANCEL_ORDER.length; i++) {
        chosen = findButton(root, CANCEL_ORDER[i]);
        if (chosen !== null) break;
    }

    var okOnlyRoot = new JPanel();
    okOnlyRoot.add(new JButton());
    okOnlyRoot.add(new JButton("  ok\\t"));
    var okFound = findButton(okOnlyRoot, "ok");

    var chooserLike = new JPanel();
    chooserLike.add(new JButton());
    chooserLike.add(new JButton());
    chooserLike.add(new JButton());
    var noneFound = null;
    for (var j = 0; j < CANCEL_ORDER.length; j++) {
        noneFound = findButton(chooserLike, CANCEL_ORDER[j]);
        if (noneFound !== null) break;
    }

    print(JSON.stringify({
        chosenText: chosen === null ? null : String(chosen.getText()),
        okFoundText: okFound === null ? null : String(okFound.getText()),
        noneFound: noneFound === null
    }));
    """
    out = _run_jjs_harness(tmp_path, probe)
    assert out["chosenText"] == " Cancel "
    assert out["okFoundText"] == "  ok\t"
    assert out["noneFound"] is True


def test_describe_and_path_collapse_roots_and_handle_missing_title(tmp_path):
    probe = """
    var frameHome = new JInternalFrame("X:/fakehome/docs/sample.tif");
    var frameRepo = new JInternalFrame("X:/work/repo/docs/wayfinder/ref.tsv");
    var frameOther = new JInternalFrame("D:/external/volume/img.tif");
    var panelNoTitle = new JPanel();

    print(JSON.stringify({
        home: describe(frameHome),
        repo: describe(frameRepo),
        other: describe(frameOther),
        noTitle: describe(panelNoTitle),
        collapsed: collapsed
    }));
    """
    out = _run_jjs_harness(tmp_path, probe)
    assert out["home"] == "JInternalFrame[<home>/...]"
    assert out["repo"] == "JInternalFrame[<repo>/docs/wayfinder/ref.tsv]"
    assert out["other"] == "JInternalFrame[<elsewhere>]"
    assert out["noTitle"] == "JPanel[]"
    assert out["collapsed"] == 2
