"""Headless guard for Analyze>Calibrate...'s Open.../Save... button panel.

Calibrator.showDialog adds a panel of AWT buttons (Calibrator.java:100,123-133) before the
dialog reads a single macro option, and new Panel() throws HeadlessException in a headless
JVM. The reference engine therefore died before calibrate(imp) ran. The driver's
``fix_calibrator_panel`` block returns a null panel and skips adding it, headless only. The
offline tests pin that guard's shape; the live tests run both engines on the same macros.
"""
from __future__ import annotations

import dataclasses
import importlib.util
import pathlib
import sys
import tempfile

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "benchmarks" / "ij_conformance.py"


def _load_runner():
    """Load the runner without leaving a bytecode cache or a flipped flag behind."""
    prior = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("ij_conformance_calibration_options", RUNNER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = prior
    return mod


ijc = _load_runner()
FLAG = "if (job.fix_calibrator_panel !== false) {"
CLEAN = ("preinit-ok hgd=null-label-skip-ok,text-areas-ok,dir-field-ok,file-field-ok,image-choice-ok,"
         "nonblocking-ok tables=functions-getRT-ok,lifecycle-ok,selection-ok "
         "cmd=channel-arranger-ok,avi-reader-ok rw=headless-tables-ok rw=results-window-sync-ok")


BATCH_FLAG = "if (job.fix_batch_processor !== false) {"


def _calibrator_block() -> str:
    js = ijc._DRIVER_JS
    return js[js.index(FLAG):js.index(BATCH_FLAG)]


# ----------------------------------------------------------------------------- offline

def test_calibrator_block_sits_after_the_results_window_block():
    js = ijc._DRIVER_JS
    assert js.count(FLAG) == 1
    assert js.index("if (job.fix_command_dialogs !== false) {") < js.index(FLAG)
    assert js.index("if (job.fix_results_window !== false) {") < js.index(FLAG) < js.index(BATCH_FLAG) < js.index('print("===PATCH ')
    # Every reference to the class lives behind the flag: with the flag off, nothing patches it.
    block = _calibrator_block()
    assert js.count("ij.plugin.filter.Calibrator") == block.count("ij.plugin.filter.Calibrator") == 3


def test_calibrator_block_is_self_contained():
    block = _calibrator_block()
    assert 'flc3.invoke(loader, "ij.plugin.filter.Calibrator") !== null' in block
    assert block.count(".toClass(loader, LegacyInjector.class.getProtectionDomain())") == 1
    assert "calc.toClass(loader" in block
    # Its own pool and editor, not the command-dialog block's names.
    for foreign in ("cmdPool", "guardCalls(", "flc2", "tablePool", "pool2"):
        assert foreign not in block, foreign
    assert 'throw new Error(method.getLongName() + " has no call to " + k)' in block
    assert "if (!(m instanceof CalCall)) return;" in block


def test_calibrator_guard_only_drops_the_button_panel_headless():
    block = _calibrator_block()
    assert 'var calHeadless = "java.awt.GraphicsEnvironment.isHeadless()";' in block
    # showDialog(Lij/ImagePlus;)Z is the one method instrumented (ij-1.54p.jar).
    assert ('calc.getDeclaredMethod("showDialog", Java.to([calPool.get("ij.ImagePlus")], '
            '"javassist.CtClass[]"))') in block
    guards = {
        "ij.plugin.filter.Calibrator.makeButtonPanel":
            '"if (" + calHeadless + ") $_ = null; else $_ = $proceed($$);"',
        "ij.gui.GenericDialog.addPanel":
            '"if (!(" + calHeadless + " && $1==null)) $proceed($$);"',
    }
    for call, body in guards.items():
        assert f'"{call}":\n                        {body}' in block, call
    # Option reads, calibrate(imp) and the curve fit are left alone.
    for untouched in ("getNext", "Macro.getValue", "Macro.setOptions", "setBody", "insertBefore",
                      "insertAfter", "insertAt", '"calibrate"', "setFunction"):
        assert untouched not in block, untouched


def test_calibrator_markers():
    block = _calibrator_block()
    assert '" cal=calibrator-ok"' in block
    assert '" cal=FAILED-already-loaded"' in block and '" cal=FAILED "' in block


@pytest.mark.parametrize("tail", [
    "cal=FAILED-already-loaded",
    "cal=FAILED Error: javassist.CtMethod has no call to ij.gui.GenericDialog.addPanel",
])
def test_driver_errors_reject_a_failed_calibrator_patch(tail):
    note = f"{CLEAN} {tail}"
    parsed = ijc.parse_driver_output(f"===PATCH {note}===\n", "", 0)
    assert parsed["patch"] == note
    assert f"patch={note!r}" in ijc._driver_errors(parsed)


def test_driver_errors_accept_the_calibrator_ok_marker():
    note = f"{CLEAN} cal=calibrator-ok"
    parsed = ijc.parse_driver_output(f"===PATCH {note}===\n", "", 0)
    assert parsed["patch"] == note
    assert not any(r.startswith("patch=") for r in ijc._driver_errors(parsed))


# ----------------------------------------------------------------------------- live

@pytest.fixture(scope="module")
def engine():
    with ijc.open_engine(core_only=True) as eng:
        yield eng


def _spec(sid: str):
    return next(s for s in ijc.load_specs() if s.id == sid)


def _no_awt(ij: dict) -> None:
    blob = "\n".join(ij.get("stdout_lines") or []) + (ij.get("stderr") or "")
    assert "HeadlessException" not in blob and "java.awt" not in blob, blob[:400]


def _dual(spec, engine) -> dict:
    py = ijc.run_fijera(spec)
    ij = ijc.run_ij1(spec, engine)
    assert not ijc._driver_errors(ij), ij
    assert ij["patch"].endswith(" cal=calibrator-ok"), ij["patch"]
    _no_awt(ij)
    row = ijc.compare(spec, py, ij)
    assert row["classification"] == "MATCH_EXACT" and row["evidence_valid"] is True, row
    assert row["ij1_metrics"] == row["py_metrics"], row
    return row["ij1_metrics"]


# Three points on y = x*x/10000: a 2nd degree polynomial fits them exactly, so the
# calibrated means of the 50 and 150 squares are 0.25 and 2.25.
_POLY = r'''
setBatchMode(true);
newImage("od", "8-bit black", 40, 40, 1);
makeRectangle(0, 0, 20, 40); setColor(50); fill();
makeRectangle(20, 0, 20, 40); setColor(150); fill();
run("Select None");
run("Calibrate...", "function=[2nd Degree Polynomial] unit=OD text1=[0 100 200] text2=[0 1 4]");
run("Set Measurements...", "area mean redirect=None decimal=4");
makeRectangle(2, 2, 10, 10); getStatistics(a, lo);
makeRectangle(24, 2, 10, 10); getStatistics(a, hi);
print("METRIC lo=" + d2s(lo, 4));
print("METRIC hi=" + d2s(hi, 4));
print("METRIC c200=" + d2s(calibrate(200), 4));
close("*");
print("METRIC nimg=" + nImages);
wins = getList("window.titles");
print("METRIC nwin=" + wins.length);
'''


@pytest.mark.fiji_live
def test_polynomial_od_curve_matches_exactly(engine):
    base = _spec("112_calibrate_od_curve_measure")
    got = _dual(dataclasses.replace(base, id="112_poly_exact", ijm=_POLY), engine)
    assert got == {"lo": "0.2500", "hi": "2.2500", "c200": "4.0000", "nimg": "0", "nwin": "0"}


# The global straight line through (0, 0) and (100, 10) carries to the next image.
_GLOBAL = r'''
setBatchMode(true);
newImage("a", "8-bit black", 20, 20, 1);
run("Calibrate...", "function=[Straight Line] unit=OD text1=[0 100] text2=[0 10] global");
close();
newImage("b", "8-bit black", 20, 20, 1);
setColor(30); fill();
getStatistics(a, mean);
print("METRIC mean_b=" + d2s(mean, 4));
close("*");
print("METRIC nimg=" + nImages);
wins = getList("window.titles");
print("METRIC nwin=" + wins.length);
'''


@pytest.mark.fiji_live
def test_global_straight_line_calibration_matches_exactly(engine):
    base = _spec("138_global_calibration_scale_and_od")
    got = _dual(dataclasses.replace(base, id="138_global_line", ijm=_GLOBAL), engine)
    assert got == {"mean_b": "3.0000", "nimg": "0", "nwin": "0"}


@pytest.mark.fiji_live
def test_corpus_calibration_specs_match_exactly(engine):
    assert _dual(_spec("112_calibrate_od_curve_measure"), engine) == {
        "m50": "0.4585", "m150": "1.3987", "unit": "OD"}
    assert _dual(_spec("138_global_calibration_scale_and_od"), engine) == {
        "unit_b": "\u00b5m", "pw_b": "0.2500", "mean_b": "1.5000",
        "unit_c": "\u00b5m", "pw_c": "0.2500", "mean_c": "2.0000",
    }
    assert _dual(_spec("169_spatial_density_calibration_figure_panel"), engine) == {
        "area_um2": "120.000", "od_mean": "2.000", "intden": "240.000",
        "flat_bd": "24", "sb_ok": "1",
    }


@pytest.mark.fiji_live
def test_flag_off_leaves_the_headless_refusal(engine):
    with tempfile.TemporaryDirectory(prefix="ij_cal_off_") as td:
        ij = ijc.run_ij1_source(_POLY, pathlib.Path(td), engine, name="cal_off", fix_calibrator_panel=False)
    assert " cal=" not in ij["patch"], ij["patch"]
    assert "HeadlessException" in (ij.get("err") or ""), ij
    # The refusal is reported and the macro runs on uncalibrated: raw pixel values.
    assert ij["metrics"] == {"lo": "50.0000", "hi": "150.0000", "c200": "200.0000", "nimg": "0", "nwin": "0"}
