"""W33.1: a headless JVM builds ``RoiManager`` without its AWT peer (``fix_roimanager``).

``RoiManager extends PlugInFrame extends java.awt.Frame`` (RoiManager.java:30, PlugInFrame.java:8)
and both constructors call ``super("ROI Manager")`` (:88, :107), which throws
``HeadlessException``. The driver allocates the instance with
``ReflectionFactory.newConstructorForSerialization`` and runs the unmodified IJ1 manager logic.
Offline tests read the embedded driver source and ``_driver_errors``; `fiji_live` tests run the
real engine (``PYFIJI_LIVE_FIJI=1``).
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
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
        spec = importlib.util.spec_from_file_location("ij_conformance_w33_under_test", RUNNER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = prior
    return mod


ijc = _load_runner()


def _rm_block() -> str:
    js = ijc._DRIVER_JS
    start = js.index("if (job.fix_roimanager !== false) {\n                        try {")
    end = js.index("return null;", start)
    return js[start:end]


# ----------------------------------------------------------------------------- offline

def test_driver_declares_the_roimanager_flag_and_gates_the_callback_on_it():
    js = ijc._DRIVER_JS
    assert "job.fix_roimanager !== false" in js
    assert "if (job.fix_roimanager !== false) {\n        useCallback = true;" in js
    assert 'var rmNote = job.fix_roimanager === false ? "rm=skipped"' in js
    assert 'if (rmNote) hgdNote += " " + rmNote;' in js


def test_roimanager_patch_allocates_without_a_constructor():
    src = _rm_block()
    for name in ("_ijcAlloc", "_ijcInit", "_ijcNew"):
        assert name in src
    assert "newConstructorForSerialization(c, oc)" in src
    assert "Object.class.getDeclaredConstructor(new Class[0])" in src
    # every non-default initialiser of RoiManager.java:47-80
    for init in ("rois = new java.util.ArrayList()", "defaultLineWidth = 1", "firstTime = true",
                 "translateX = 10.0", "translateY = 10.0", "multiCropShow = true",
                 "recordShowAll = true", "errorMessage = null"):
        assert init in src, init
    assert src.count("_ijcAlloc(java.awt.Checkbox.class)") == 2


def test_every_roimanager_rewrite_is_guarded_on_headless():
    src = _rm_block()
    assert src.count("java.awt.GraphicsEnvironment.isHeadless()") == 2
    assert "if (java.awt.GraphicsEnvironment.isHeadless()) $_ = ij.plugin.frame.RoiManager._ijcNew(" in src
    assert " else $_ = $proceed($$);" in src
    assert ('if (java.awt.GraphicsEnvironment.isHeadless() && $2.equals(\\"ij.plugin.frame.RoiManager\\"))'
            in src)
    for cn in ("ij.macro.Functions", "ij.macro.Interpreter", "ij.plugin.OverlayCommands",
               "ij.plugin.frame.RoiManager"):
        assert f'"{cn}"' in src
    assert "getDeclaredMethod(\"runPlugIn\"" in src


def test_roimanager_patch_has_its_own_try_catch_after_the_tables_note():
    js = ijc._DRIVER_JS
    tables = js.index('tablesNote = (patchTables ? "tables=" : "callback=") + "FAILED "')
    rm = js.index("if (job.fix_roimanager !== false) {\n                        try {")
    assert tables < rm
    src = _rm_block()
    assert "if (rmHits < 4) throw" in src
    assert 'rmNote = "rm=headless-ok(" + rmHits + ")";' in src
    assert 'rmNote = "rm=FAILED " + String(e)' in src
    assert "tablesNote" not in src


def test_skipped_and_unapplied_notes_never_contain_failed():
    js = ijc._DRIVER_JS
    assert '"rm=skipped"' in js
    assert '"rm=skipped-no-tables"' in js
    assert "FAILED" not in "rm=skipped" and "FAILED" not in "rm=skipped-no-tables"


def test_nonblocking_hook_slice_still_calls_get_string_arg_once():
    js = ijc._DRIVER_JS
    hook = js[js.index("if (job.fix_hgd_nonblocking !== false) {"):js.index("if (!patchTables) return null;")]
    assert hook.count("getStringArg()") == 1
    assert "fix_roimanager" not in hook


def _result(patch: str) -> dict:
    return {"rc": 0, "patch": patch, "ms": 5, "marker_errors": [], "dump_commands": True}


def test_driver_errors_accept_headless_ok_and_skipped():
    ok = "preinit-ok hgd=null-label-skip-ok tables=functions-getRT-ok,lifecycle-ok rm=headless-ok(5)"
    assert ijc._driver_errors(_result(ok)) == []
    assert ijc._driver_errors(_result("preinit-ok hgd=null-label-skip-ok rm=skipped")) == []
    assert ijc._driver_errors(_result("preinit-ok hgd=null-label-skip-ok rm=skipped-no-tables")) == []


def test_driver_errors_flag_a_failed_roimanager_patch():
    bad = "preinit-ok hgd=null-label-skip-ok rm=FAILED java.lang.Error: only 3 RoiManager"
    reasons = ijc._driver_errors(_result(bad))
    assert reasons and "rm=FAILED" in reasons[0]


# ----------------------------------------------------------------------------- live

_RM_SPECS = ("11_roimanager_grid_measure", "12_roimanager_particle_extract",
             "92_roimanager_update_rename_sort_list_remove", "108_roimanager_booleans_and_combine_xor")


def _run(args: list[str], tmp_path: pathlib.Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return subprocess.run([sys.executable, str(RUNNER), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, timeout=1800, cwd=tmp_path)


@pytest.mark.fiji_live
def test_live_core_only_canaries_pass_five_of_five(tmp_path):
    out = tmp_path / "canaries.json"
    p = _run(["--core-only", "--canaries", "--out", str(out)], tmp_path)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    assert "3/3 fatal canaries pass" in p.stdout
    canaries = json.loads(out.read_text(encoding="utf-8"))["canaries"]
    assert len(canaries) == 5
    assert all(c["pass"] for c in canaries)
    assert all("rm=headless-ok" in c["patch"] for c in canaries)


@pytest.mark.fiji_live
def test_live_roimanager_specs_match_exactly_in_a_headless_jvm(tmp_path):
    out = tmp_path / "rows.json"
    contract = tmp_path / "contract.json"
    p = _run(["--core-only", "--only", ",".join(_RM_SPECS), "--workers", "2",
              "--out", str(out), "--contract-out", str(contract)], tmp_path)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
    assert sorted(r["id"] for r in rows) == sorted(_RM_SPECS)
    for r in rows:
        assert r["classification"] == "MATCH_EXACT", r["id"]
        assert "rm=headless-ok" in r["ij1_patch"], r["id"]
    assert validate_result_report(json.loads(contract.read_text(encoding="utf-8"))) == []


# ----------------------------------------------------------------------------- W33.2 corpus idioms
# Opener.java:1042-1043 refuses open(RoiSet.zip) in batch-mode macros (specs 81 and 85), instructing
# callers to use roiManager("Open", path). Spec 90 runs with setBatchMode(false) and stays untouched
# as an honest headless NO-GO (Opener.java:1045 -> Interpreter.java:103-104 forces batchMode=true
# inside the nested IJ.runMacro when IJ.getInstance()==null, discarding the ephemeral RoiManager).
# RoiManager.multiCrop (RoiManager.java:1380-1421) never calls mkdir() before FileSaver.java:127
# (specs 119 and 120).

_IDIOM_SPECS = ("81_roimanager_styling_translate_zip", "85_rounded_make_rectangle_overlay_measure",
                "119_roimanager_multicrop_patch_extraction",
                "120_b32_end_to_end_patch_profile_od_pipeline")


def _spec_ijm(spec_id: str) -> str:
    import benchmarks.macro_corpus as macro_corpus

    return next(s for s in macro_corpus.MACROS if s.id == spec_id).ijm


def test_zip_specs_load_the_roiset_through_roimanager_open():
    for sid in _IDIOM_SPECS[:2]:
        ijm = _spec_ijm(sid)
        assert 'roiManager("Open", zipPath);' in ijm, sid
        assert "\nopen(zipPath);" not in ijm, sid
    assert 'open("{WORKDIR}/RoiSet_90.zip");' in _spec_ijm(
        "90_batch_single_slice_roiset_qc_pipeline")


def test_multicrop_specs_make_their_output_directory_first():
    for sid, name in (("119_roimanager_multicrop_patch_extraction", "cropDir"),
                      ("120_b32_end_to_end_patch_profile_od_pipeline", "cropDir")):
        ijm = _spec_ijm(sid)
        assert f"File.makeDirectory({name});" in ijm, sid
        assert ijm.index(f"File.makeDirectory({name});") < ijm.index("RoiManager.multiCrop("), sid


@pytest.mark.fiji_live
@pytest.mark.parametrize("core_only", [False, True])
def test_live_corpus_idiom_specs_match_exactly(tmp_path, core_only):
    out = tmp_path / "rows.json"
    contract = tmp_path / "contract.json"
    args = (["--core-only"] if core_only else []) + [
        "--only", ",".join(_IDIOM_SPECS), "--workers", "2", "--out", str(out),
        "--contract-out", str(contract)]
    p = _run(args, tmp_path)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"]
    assert sorted(r["id"] for r in rows) == sorted(_IDIOM_SPECS)
    for r in rows:
        assert r["classification"] == "MATCH_EXACT", r["id"]
    assert validate_result_report(json.loads(contract.read_text(encoding="utf-8"))) == []
