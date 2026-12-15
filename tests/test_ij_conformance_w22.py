"""W22.2: the headless ``seedPluginsTable`` strips ``[shortcut]`` suffixes the way IJ1 does.

Transcribes ``ij/Menus.java:529-538``: a trailing ``[shortcut]`` leaves the label only when
``Menus.convertShortcutToCode`` returns a positive, non-function-key code, and nothing trims
afterwards. Offline tests read the embedded driver source; `fiji_live` tests run the real engine.
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

from pyfiji.bench_core import validate_result_report

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "benchmarks" / "ij_conformance.py"


def _load_runner():
    prior = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("ij_conformance_w22_under_test", RUNNER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = prior
    return mod


ijc = _load_runner()


def _seed_plugins_table_source() -> str:
    js = ijc._DRIVER_JS
    start = js.index("function seedPluginsTable(")
    end = js.index("var builtins = {", start)
    return js[start:end]


# ----------------------------------------------------------------------------- offline

def test_seed_plugins_table_transcribes_the_menus_strip():
    src = _seed_plugins_table_source()
    assert "Menus.convertShortcutToCode(" in src
    assert "KeyEvent.VK_F1" in src and "KeyEvent.VK_F12" in src
    assert "label.lastIndexOf('[')" in src
    assert "label.substring(0, ob)" in src
    assert "kc > 0 && !isFKey" in src


def test_seed_plugins_table_never_trims_the_stripped_label_nor_uses_es6_endswith():
    src = _seed_plugins_table_source()
    assert ".endsWith(" not in src  # Nashorn is ES5.1 (docs/agents/measuring.md)
    # the only .trim() calls are on the raw line and the class column, never on the label
    assert not re.search(r"label\s*=\s*label\.trim\(|label\.substring\([^)]*\)\.trim\(", src)
    assert "label.trim(" not in src


def test_keyevent_is_declared_before_seed_plugins_table():
    js = ijc._DRIVER_JS
    assert js.index('var KeyEvent = Java.type("java.awt.event.KeyEvent");') < js.index(
        "function seedPluginsTable(")


# ----------------------------------------------------------------------------- live

def _raw_command_keys() -> list[str]:
    """Every key of the seeded table, trailing spaces intact (``dump_commands`` strips them)."""
    with ijc.open_engine(core_only=True) as engine:
        r = ijc.run_jjs({"patch": True, "dump_commands": True, "extra_commands": engine.extra_commands,
                         "ijm_path": "", "timeout_ms": 1000}, engine, timeout_s=300)
    assert not r["err"], r["err"]
    return [ln[len("===CMD "):].rstrip("\r\n") for ln in r["stdout_lines"] if ln.startswith("===CMD ")]


@pytest.fixture(scope="module")
def live_keys():
    return _raw_command_keys()


@pytest.mark.fiji_live
def test_live_stripped_labels_are_registered(live_keys):
    keys = set(live_keys)
    for name in ("Add Selection...", "Overlay Options...", "Select First Lane", "Flatten",
                 "Properties... "):
        assert name in keys, name


@pytest.mark.fiji_live
def test_live_unstripped_labels_are_gone(live_keys):
    keys = set(live_keys)
    for name in ("Add Selection...[b]", "Overlay Options...[Y]", "Select First Lane[1]"):
        assert name not in keys, name


@pytest.mark.fiji_live
def test_live_function_key_labels_are_kept_unstripped(live_keys):
    # IJ1 keeps F1..F12 in the label (Menus.java:534-536); vacuous when IJ_Props has none.
    f_keys = [k for k in live_keys if re.search(r"\[F(?:[1-9]|1[0-2])\]$", k)]
    for k in f_keys:
        assert k.rindex("[") > 0, k


def _run_only(spec_id: str, tmp_path: pathlib.Path) -> dict:
    out = tmp_path / f"{spec_id}.json"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    p = subprocess.run([sys.executable, str(RUNNER), "--core-only", "--only", spec_id,
                        "--out", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=env, timeout=900)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
    assert len(rows) == 1
    return rows[0]


@pytest.mark.fiji_live
def test_live_overlay_options_hide_show_apply_matches_exactly(tmp_path):
    row = _run_only("72_overlay_options_hide_show_apply", tmp_path)
    assert row["classification"] == "MATCH_EXACT"
    assert row["n_shared_metrics"] == 7
    assert row["n_diff_abs"] == 0


@pytest.mark.fiji_live
def test_live_composite_avi_writer_runs_past_add_selection(tmp_path):
    row = _run_only("64_composite_avi_writer_roundtrip", tmp_path)
    assert row["classification"] != "LAYER_B_OR_FIJI_EXT"
    assert row["n_shared_metrics"] == 12


@pytest.mark.fiji_live
def test_live_core_subset_canaries_still_pass(tmp_path):
    out = tmp_path / "rows.json"
    contract = tmp_path / "contract.json"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    p = subprocess.run([sys.executable, str(RUNNER), "--core-only", "--canaries", "--core-subset",
                        "--out", str(out), "--contract-out", str(contract)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=env, timeout=1800)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    assert "3/3 fatal canaries pass" in p.stdout
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
    assert len(rows) == 10
    assert all(r["classification"] == "MATCH_EXACT" for r in rows)
    assert validate_result_report(json.loads(contract.read_text(encoding="utf-8"))) == []
