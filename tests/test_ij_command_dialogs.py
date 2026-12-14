"""Headless guards for command dialogs that reach into their GenericDialog's AWT fields.

ChannelArranger wires a TextListener onto its order field (ChannelArranger.java:43-46)
and AVI_Reader blanks and refills its Last field (AVI_Reader.java:525-527,544-546). The
patcher's HeadlessGenericDialog has no such fields, and it drops addFileField, so both
commands died in the reference engine before doing any work. The offline tests pin the
guard shape in the driver; the live tests run both engines on the same macros.
"""
from __future__ import annotations

import dataclasses
import importlib.util
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "benchmarks" / "ij_conformance.py"


def _load_runner():
    """Load the runner without leaving a bytecode cache or a flipped flag behind."""
    prior = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("ij_conformance_command_dialogs", RUNNER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = prior
    return mod


ijc = _load_runner()
HEADLESS_NULL = "java.awt.GraphicsEnvironment.isHeadless()"


def _command_block() -> str:
    js = ijc._DRIVER_JS
    return js[js.index("if (job.fix_command_dialogs !== false) {"):js.index('// Emulate the desktop "Results" window.')]


# ----------------------------------------------------------------------------- offline

def test_command_dialog_guards_are_scoped_to_two_methods():
    block = _command_block()
    assert 'cmdPool.get("ij.plugin.ChannelArranger")' in block
    assert 'ca.getDeclaredMethod("run", Java.to([cmdPool.get("java.lang.String")], "javassist.CtClass[]"))' in block
    assert 'cmdPool.get("ij.plugin.AVI_Reader")' in block
    assert 'avi.getDeclaredMethod("showDialog")' in block
    # A guard whose call site has gone is an error, never a silent no-op.
    assert 'throw new Error(method.getLongName() + " has no call to " + k)' in block
    assert "if (!(m instanceof MethodCall)) return;" in block
    # Defined once, before anything resolves them, and reported in the marker.
    assert 'flc2.invoke(loader, "ij.plugin.ChannelArranger") !== null' in block
    assert 'flc2.invoke(loader, "ij.plugin.AVI_Reader") !== null' in block
    assert block.count(".toClass(loader, LegacyInjector.class.getProtectionDomain())") == 2
    assert '" cmd=channel-arranger-ok,avi-reader-ok"' in block
    assert '" cmd=FAILED-already-loaded"' in block and '" cmd=FAILED "' in block


def test_command_dialog_guards_only_touch_null_fields():
    block = _command_block()
    assert 'var headless = "' + HEADLESS_NULL + '";' in block
    guards = {
        "java.util.Vector.elementAt":
            '"if (" + headless + " && ($0==null || $1>=$0.size())) $_ = null; else $_ = $proceed($$);"',
        "java.awt.TextField.addTextListener":
            '"if (!(" + headless + " && $0==null)) $proceed($$);"',
        "java.util.Vector.lastElement":
            '"if (" + headless + " && ($0==null || $0.isEmpty())) $_ = null; else $_ = $proceed($$);"',
        "java.awt.TextField.setText":
            '"if (!(" + headless + " && $0==null)) $proceed($$);"',
        # An empty Last field becomes "0" (AVI_Reader.java:544-545): with no field, report
        # it nonempty so the dialog's own last= default stands.
        "java.awt.TextField.getText":
            '"if (" + headless + " && $0==null) $_ = \\"0\\"; else $_ = $proceed($$);"',
    }
    for call, body in guards.items():
        assert f'"{call}":\n                        {body}' in block, call
    # Macro parsing, the dialog itself and the commands' real work are left alone.
    for untouched in ("getNext", "Macro.getValue", "Macro.setOptions", "setBody", "insertBefore", "insertAt"):
        assert untouched not in block, untouched


def test_command_dialog_marker_keeps_the_results_window_note_last():
    js = ijc._DRIVER_JS
    assert js.index("if (job.fix_command_dialogs !== false) {") < js.index("if (job.fix_results_window !== false) {")
    assert js.index("if (job.fix_command_dialogs !== false) {") < js.index('print("===PATCH ')


def test_file_fields_register_a_string_field_like_desktop_imagej():
    js = ijc._DRIVER_JS
    assert "var patchHgd = job.fix_hgd_dir_field !== false || job.fix_hgd_file_field !== false;" in js
    block = js[js.index("if (job.fix_hgd_file_field !== false) {"):js.index("hgd.toClass(loader")]
    guard = "if (java.awt.GraphicsEnvironment.isHeadless() && ij.Macro.getOptions()!=null) {"
    assert block.count(guard) == 2
    assert 'getDeclaredMethod("addFileField", Java.to([strT, strT], "javassist.CtClass[]")).insertBefore(' in block
    assert ('getDeclaredMethod("addFileField", Java.to([strT, strT, CtClass.intType], "javassist.CtClass[]"))'
            ".insertBefore(") in block
    # GenericDialog.java:361-368: columns clamp to [25, 60] and the path is not altered.
    assert "int columns = $2!=null ? Math.max($2.length(), 25) : 25;" in block
    assert "if (columns>60) columns = 60;" in block
    assert "addStringField($1, $2, columns); return;" in block and "addStringField($1, $2, $3); return;" in block
    assert 'notes.push("file-field-ok");' in block


def test_a_full_marker_with_command_guards_is_a_clean_patch():
    note = ("preinit-ok hgd=null-label-skip-ok,text-areas-ok,dir-field-ok,file-field-ok,image-choice-ok,"
            "nonblocking-ok tables=functions-getRT-ok,lifecycle-ok cmd=channel-arranger-ok,avi-reader-ok "
            "rw=headless-tables-ok rw=results-window-sync-ok")
    out = f"===PATCH {note}===\n"
    parsed = ijc.parse_driver_output(out, "", 0)
    assert parsed["patch"] == note
    reasons = ijc._driver_errors(parsed)
    assert not any(r.startswith("patch=") for r in reasons), reasons


# ----------------------------------------------------------------------------- live

@pytest.fixture(scope="module")
def engine():
    with ijc.open_engine(core_only=True) as eng:
        yield eng


def _spec(sid: str):
    return next(s for s in ijc.load_specs() if s.id == sid)


def _dual(spec, engine) -> dict:
    py = ijc.run_fijera(spec)
    ij = ijc.run_ij1(spec, engine)
    assert not ijc._driver_errors(ij), ij
    assert "cmd=channel-arranger-ok,avi-reader-ok" in ij["patch"], ij["patch"]
    return ijc.compare(spec, py, ij)


def _num(row: dict, side: str) -> dict:
    return {k: float(v) for k, v in row[f"{side}_metrics"].items()}


@pytest.mark.fiji_live
def test_channel_arranger_spec_matches_exactly(engine):
    row = _dual(_spec("145_channel_arranger_reorder_ratio"), engine)
    assert row["classification"] == "MATCH_EXACT", row
    want = {"ch": 3, "fr": 2, "v1": 4000, "v2": 1000, "v3": 2000, "ratio": 4}
    assert _num(row, "ij1") == want and _num(row, "py") == want


_ARRANGE = r'''
setBatchMode(true);
open("{WORKDIR}/arr_145.tif");
run("Make Composite", "display=Composite");
run("Arrange Channels...", "new=ORDER");
Stack.getDimensions(w, h, ch, sl, fr);
print("METRIC ch=" + ch);
print("METRIC fr=" + fr);
print("METRIC n=" + nImages);
for (c = 1; c <= ch; c++) {
    Stack.setPosition(c, 1, 2);
    print("METRIC c" + c + "=" + d2s(getPixel(4, 4), 2));
}
close("*");
'''


@pytest.mark.parametrize(("order", "want"), [
    ("321", {"ch": 3, "fr": 2, "c1": 4400, "c2": 2200, "c3": 1100}),
    ("31", {"ch": 2, "fr": 2, "c1": 4400, "c2": 1100}),
])
@pytest.mark.fiji_live
def test_channel_arranger_alternate_orders_match(engine, order, want):
    base = _spec("145_channel_arranger_reorder_ratio")
    spec = dataclasses.replace(base, id=f"145_order_{order}", ijm=_ARRANGE.replace("ORDER", order))
    row = _dual(spec, engine)
    assert row["classification"] == "MATCH_EXACT", row
    got = _num(row, "ij1")
    assert {k: got[k] for k in want} == want and got == _num(row, "py")


@pytest.mark.fiji_live
def test_channel_arranger_rejects_a_non_digit_order_in_both_engines(engine):
    base = _spec("145_channel_arranger_reorder_ratio")
    spec = dataclasses.replace(base, id="145_order_bad", ijm=_ARRANGE.replace("ORDER", "3x1"))
    row = _dual(spec, engine)
    # ChannelArranger.java:55-59. The dialog read new= and validated it; inside a macro the
    # IJ.error aborts the run in both engines, before any metric line.
    message = 'Non-digit in new order string: "3x1"'
    assert row["ij1_interp_was_error"] is True and row["ij1_interp_error_message"] == message, row
    assert message in row["pyfiji_errors"], row
    assert row["ij1_metrics"] == {} and row["py_metrics"] == {}


@pytest.mark.fiji_live
def test_avi_reader_writer_spec_matches_exactly(engine):
    row = _dual(_spec("154_avi_reader_writer_mjpg_yuv_codecs"), engine)
    assert row["classification"] == "MATCH_EXACT", row
    want = {"yuv_sl": 2, "mjpg_sl": 2, "none_sl": 3, "none_m1": 40, "none_m3": 200, "jpg_sl": 3}
    assert _num(row, "ij1") == want and _num(row, "py") == want


_FRAMES = r'''
setBatchMode(true);
newImage("range_154", "8-bit black", 16, 16, 3);
setSlice(1); setColor(40); fill();
setSlice(2); setColor(120); fill();
setSlice(3); setColor(200); fill();
run("AVI... ", "compression=None frame=12 save=[{WORKDIR}/range_154.avi]");
close();
function probe(key, extra) {
    run("AVI...", "open=[{WORKDIR}/range_154.avi] convert" + extra);
    n = nSlices;
    setSlice(1); getStatistics(a, m);
    close();
    print("METRIC " + key + "_sl=" + n);
    print("METRIC " + key + "_m=" + d2s(m, 2));
}
probe("all", "");
probe("first2", " first=2");
probe("last2", " last=2");
probe("last0", " last=0");
probe("skip1", " last=-1");
probe("only2", " first=2 last=2");
'''


@pytest.mark.fiji_live
def test_avi_reader_frame_range_matches(engine):
    spec = dataclasses.replace(_spec("154_avi_reader_writer_mjpg_yuv_codecs"), id="154_frame_range", ijm=_FRAMES)
    row = _dual(spec, engine)
    assert row["classification"] == "MATCH_EXACT", row
    got = _num(row, "ij1")
    # An omitted or zero Last reads to the end; a negative one skips frames from the end.
    assert {k: got[k] for k in got if k.endswith("_sl")} == {
        "all_sl": 3, "first2_sl": 2, "last2_sl": 2, "last0_sl": 3, "skip1_sl": 2, "only2_sl": 1}
    assert got["first2_m"] == 120 and got["only2_m"] == 120 and got["all_m"] == 40
    assert got == _num(row, "py")
